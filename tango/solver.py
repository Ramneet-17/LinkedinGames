#!/usr/bin/env python3
"""Solver for LinkedIn Tango puzzles (Sun & Moon binary grid logic).

Rules (6x6 standard, any even N x N supported):
- Every cell holds either a Sun ('S') or a Moon ('M').
- Every row and every column has exactly N/2 Suns and N/2 Moons.
- No three identical symbols may appear consecutively horizontally or vertically.
- Edge clues between adjacent cells:
  - '=' (equal): both cells must have the same symbol.
  - 'x' (cross): both cells must have opposite symbols.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

Cell = Tuple[int, int]
Edge = Tuple[Cell, Cell, str]  # (a, b, '=' or 'x')
Grid = List[List[str]]  # 'S', 'M', or '.'

EMPTY = "."
SUN = "S"
MOON = "M"


@dataclass(frozen=True)
class Puzzle:
    size: int
    grid: Tuple[Tuple[str, ...], ...]
    edges: Tuple[Edge, ...]


def _norm_cell_char(raw: str) -> str:
    ch = raw.strip().upper()
    if ch in (".", "0", "_", ""):
        return EMPTY
    if ch in ("S", "SUN", "☀", "O"):
        return SUN
    if ch in ("M", "MOON", "☾", "C"):
        return MOON
    raise ValueError(f"Invalid Tango cell token {raw!r}; expected '.', 'S', or 'M'.")


def _norm_edge_kind(raw: str) -> str:
    k = raw.strip().lower()
    if k in ("=", "eq", "equal", "same"):
        return "="
    if k in ("x", "×", "cross", "opp", "opposite", "neq", "!="):
        return "x"
    raise ValueError(f"Invalid Tango edge constraint {raw!r}; expected '=' or 'x'.")


def parse_json(text: str) -> Puzzle:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON input: {exc}") from exc
    if not isinstance(data, dict) or "grid" not in data:
        raise ValueError("JSON input must be an object with a 'grid' field.")

    raw_grid = data["grid"]
    if not isinstance(raw_grid, list) or not raw_grid:
        raise ValueError("'grid' must be a non-empty list of rows.")
    grid: Grid = []
    for row in raw_grid:
        if isinstance(row, str):
            tokens = row.split() if any(ch.isspace() for ch in row.strip()) else list(row.strip())
        elif isinstance(row, list):
            tokens = [str(c) for c in row]
        else:
            raise ValueError("Each row in 'grid' must be a string or list.")
        grid.append([_norm_cell_char(tok) for tok in tokens])

    size = len(grid)
    edges: List[Edge] = []
    for idx, item in enumerate(data.get("edges", [])):
        if not isinstance(item, dict):
            raise ValueError(f"Edge #{idx + 1} must be an object.")
        if "a" in item and "b" in item:
            a = (int(item["a"][0]), int(item["a"][1]))
            b = (int(item["b"][0]), int(item["b"][1]))
        elif all(k in item for k in ("r1", "c1", "r2", "c2")):
            a = (int(item["r1"]), int(item["c1"]))
            b = (int(item["r2"]), int(item["c2"]))
        else:
            raise ValueError(f"Edge #{idx + 1} must specify 'a'/'b' or 'r1'/'c1'/'r2'/'c2'.")
        kind = _norm_edge_kind(str(item.get("kind") or item.get("op") or ""))
        if a > b:
            a, b = b, a
        edges.append((a, b, kind))

    puzzle = Puzzle(size=size, grid=tuple(tuple(r) for r in grid), edges=tuple(edges))
    validate_puzzle(puzzle)
    return puzzle


def parse_text(text: str) -> Puzzle:
    """Parse plain-text Tango board with optional 'edges:' lines (1-indexed r1 c1 r2 c2 =|x)."""
    grid_lines: List[str] = []
    edge_lines: List[str] = []
    in_edges = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("edges:"):
            in_edges = True
            rest = line[len("edges:") :].strip()
            if rest:
                edge_lines.append(rest)
            continue
        if in_edges:
            edge_lines.append(line)
        else:
            grid_lines.append(line)

    if not grid_lines:
        raise ValueError("Input Tango grid is empty.")

    grid: Grid = []
    for line in grid_lines:
        if "," in line:
            tokens = [t.strip() for t in line.split(",")]
        elif any(ch.isspace() for ch in line):
            tokens = line.split()
        else:
            tokens = list(line)
        grid.append([_norm_cell_char(tok) for tok in tokens])

    edges: List[Edge] = []
    for line in edge_lines:
        parts = line.replace(",", " ").split()
        if len(parts) != 5:
            raise ValueError(f"Invalid edge line {line!r}; expected 'r1 c1 r2 c2 =|x'.")
        r1, c1, r2, c2 = int(parts[0]) - 1, int(parts[1]) - 1, int(parts[2]) - 1, int(parts[3]) - 1
        kind = _norm_edge_kind(parts[4])
        a, b = (r1, c1), (r2, c2)
        if a > b:
            a, b = b, a
        edges.append((a, b, kind))

    puzzle = Puzzle(size=len(grid), grid=tuple(tuple(r) for r in grid), edges=tuple(edges))
    validate_puzzle(puzzle)
    return puzzle


def parse_puzzle(text: str) -> Puzzle:
    stripped = text.lstrip()
    if not stripped:
        raise ValueError("Input Tango puzzle is empty.")
    if stripped.startswith("{"):
        return parse_json(stripped)
    return parse_text(text)


def validate_puzzle(puzzle: Puzzle) -> None:
    n = puzzle.size
    if n < 2 or n % 2 != 0:
        raise ValueError(f"Tango grid size must be a positive even integer, got {n}.")
    if len(puzzle.grid) != n:
        raise ValueError(f"Expected {n} rows, got {len(puzzle.grid)}.")
    for r, row in enumerate(puzzle.grid):
        if len(row) != n:
            raise ValueError(f"Row {r + 1} has {len(row)} columns, expected {n}.")
        for ch in row:
            if ch not in (EMPTY, SUN, MOON):
                raise ValueError(f"Invalid symbol {ch!r} in row {r + 1}.")

    seen_edges: Dict[Tuple[Cell, Cell], str] = {}
    for (r1, c1), (r2, c2), kind in puzzle.edges:
        if not (0 <= r1 < n and 0 <= c1 < n and 0 <= r2 < n and 0 <= c2 < n):
            raise ValueError(f"Edge ({r1}, {c1}) - ({r2}, {c2}) is out of bounds.")
        if abs(r1 - r2) + abs(c1 - c2) != 1:
            raise ValueError(f"Edge ({r1}, {c1}) - ({r2}, {c2}) must connect adjacent cells.")
        if kind not in ("=", "x"):
            raise ValueError(f"Invalid edge kind {kind!r}.")
        pair = ((r1, c1), (r2, c2)) if (r1, c1) <= (r2, c2) else ((r2, c2), (r1, c1))
        if pair in seen_edges and seen_edges[pair] != kind:
            raise ValueError(f"Conflicting edge clues between {pair[0]} and {pair[1]}.")
        seen_edges[pair] = kind


def _opposite(sym: str) -> str:
    return MOON if sym == SUN else SUN


def solve(puzzle: Puzzle, max_solutions: int = 2) -> List[Grid]:
    """Solve a LinkedIn Tango puzzle and return up to `max_solutions` solved grids."""
    validate_puzzle(puzzle)
    n = puzzle.size
    half = n // 2

    adj: Dict[Cell, List[Tuple[Cell, str]]] = {(r, c): [] for r in range(n) for c in range(n)}
    for a, b, kind in puzzle.edges:
        adj[a].append((b, kind))
        adj[b].append((a, kind))

    board: Grid = [list(row) for row in puzzle.grid]
    solutions: List[Grid] = []

    def is_consistent_local(r: int, c: int, sym: str) -> bool:
        # Row/col quota
        if sum(1 for cc in range(n) if board[r][cc] == sym) >= half:
            return False
        if sum(1 for rr in range(n) if board[rr][c] == sym) >= half:
            return False
        # No 3 in a row horizontally
        for dc0 in (-2, -1, 0):
            cs = [c + dc0, c + dc0 + 1, c + dc0 + 2]
            if 0 <= cs[0] and cs[2] < n:
                vals = [sym if cc == c else board[r][cc] for cc in cs]
                if vals == [sym, sym, sym]:
                    return False
        # No 3 in a row vertically
        for dr0 in (-2, -1, 0):
            rs = [r + dr0, r + dr0 + 1, r + dr0 + 2]
            if 0 <= rs[0] and rs[2] < n:
                vals = [sym if rr == r else board[rr][c] for rr in rs]
                if vals == [sym, sym, sym]:
                    return False
        # Edge constraints
        for (nr, nc), kind in adj[(r, c)]:
            nv = board[nr][nc]
            if nv != EMPTY:
                if kind == "=" and nv != sym:
                    return False
                if kind == "x" and nv == sym:
                    return False
        return True

    def place_and_propagate(trail: List[Cell], r: int, c: int, sym: str) -> bool:
        if board[r][c] != EMPTY:
            return board[r][c] == sym
        if not is_consistent_local(r, c, sym):
            return False
        board[r][c] = sym
        trail.append((r, c))

        queue: List[Cell] = [(r, c)]
        while queue:
            cr, cc = queue.pop()
            val = board[cr][cc]

            # 1. Edge propagation
            for (nr, nc), kind in adj[(cr, cc)]:
                want = val if kind == "=" else _opposite(val)
                if board[nr][nc] == EMPTY:
                    if not is_consistent_local(nr, nc, want):
                        return False
                    board[nr][nc] = want
                    trail.append((nr, nc))
                    queue.append((nr, nc))
                elif board[nr][nc] != want:
                    return False

            # 2. Row/col quota completion
            for sym_check in (SUN, MOON):
                opp = _opposite(sym_check)
                r_count = sum(1 for k in range(n) if board[cr][k] == sym_check)
                if r_count > half:
                    return False
                if r_count == half:
                    for k in range(n):
                        if board[cr][k] == EMPTY:
                            if not is_consistent_local(cr, k, opp):
                                return False
                            board[cr][k] = opp
                            trail.append((cr, k))
                            queue.append((cr, k))
                c_count = sum(1 for k in range(n) if board[k][cc] == sym_check)
                if c_count > half:
                    return False
                if c_count == half:
                    for k in range(n):
                        if board[k][cc] == EMPTY:
                            if not is_consistent_local(k, cc, opp):
                                return False
                            board[k][cc] = opp
                            trail.append((k, cc))
                            queue.append((k, cc))

            # 3. No-three-in-a-row pairs & sandwiches on affected row and column
            for c0 in range(n - 2):
                line = (board[cr][c0], board[cr][c0 + 1], board[cr][c0 + 2])
                for s in (SUN, MOON):
                    opp = _opposite(s)
                    if line == (s, s, EMPTY):
                        if not is_consistent_local(cr, c0 + 2, opp):
                            return False
                        board[cr][c0 + 2] = opp
                        trail.append((cr, c0 + 2))
                        queue.append((cr, c0 + 2))
                    elif line == (EMPTY, s, s):
                        if not is_consistent_local(cr, c0, opp):
                            return False
                        board[cr][c0] = opp
                        trail.append((cr, c0))
                        queue.append((cr, c0))
                    elif line == (s, EMPTY, s):
                        if not is_consistent_local(cr, c0 + 1, opp):
                            return False
                        board[cr][c0 + 1] = opp
                        trail.append((cr, c0 + 1))
                        queue.append((cr, c0 + 1))
                    elif line == (s, s, s):
                        return False

            for r0 in range(n - 2):
                line = (board[r0][cc], board[r0 + 1][cc], board[r0 + 2][cc])
                for s in (SUN, MOON):
                    opp = _opposite(s)
                    if line == (s, s, EMPTY):
                        if not is_consistent_local(r0 + 2, cc, opp):
                            return False
                        board[r0 + 2][cc] = opp
                        trail.append((r0 + 2, cc))
                        queue.append((r0 + 2, cc))
                    elif line == (EMPTY, s, s):
                        if not is_consistent_local(r0, cc, opp):
                            return False
                        board[r0][cc] = opp
                        trail.append((r0, cc))
                        queue.append((r0, cc))
                    elif line == (s, EMPTY, s):
                        if not is_consistent_local(r0 + 1, cc, opp):
                            return False
                        board[r0 + 1][cc] = opp
                        trail.append((r0 + 1, cc))
                        queue.append((r0 + 1, cc))
                    elif line == (s, s, s):
                        return False

        return True

    def undo(trail: List[Cell], checkpoint: int) -> None:
        while len(trail) > checkpoint:
            ur, uc = trail.pop()
            board[ur][uc] = EMPTY

    # Initial consistency check & propagation for prefilled clues
    init_trail: List[Cell] = []
    prefilled = [(r, c, puzzle.grid[r][c]) for r in range(n) for c in range(n) if puzzle.grid[r][c] != EMPTY]
    # Clear temporarily so place_and_propagate checks every clue strictly
    for r, c, _ in prefilled:
        board[r][c] = EMPTY
    for r, c, sym in prefilled:
        if not place_and_propagate(init_trail, r, c, sym):
            return []

    def backtrack() -> None:
        if len(solutions) >= max_solutions:
            return
        empties = [(r, c) for r in range(n) for c in range(n) if board[r][c] == EMPTY]
        if not empties:
            solutions.append([row[:] for row in board])
            return
        # Prefer cells constrained by edge clues or fuller rows/columns
        r, c = max(
            empties,
            key=lambda cell: (
                len(adj[cell]),
                sum(1 for k in range(n) if board[cell[0]][k] != EMPTY)
                + sum(1 for k in range(n) if board[k][cell[1]] != EMPTY),
            ),
        )
        for sym in (SUN, MOON):
            if len(solutions) >= max_solutions:
                return
            cp = len(init_trail)
            if place_and_propagate(init_trail, r, c, sym):
                backtrack()
            undo(init_trail, cp)

    backtrack()
    return solutions


def verify_solution(puzzle: Puzzle, solved: Grid) -> bool:
    """Independently verify that a solved Tango grid satisfies all rules."""
    n = puzzle.size
    half = n // 2
    if len(solved) != n or any(len(row) != n for row in solved):
        return False

    for r in range(n):
        for c in range(n):
            if solved[r][c] not in (SUN, MOON):
                return False
            if puzzle.grid[r][c] != EMPTY and solved[r][c] != puzzle.grid[r][c]:
                return False

    for r in range(n):
        if solved[r].count(SUN) != half or solved[r].count(MOON) != half:
            return False
        for c in range(n - 2):
            if solved[r][c] == solved[r][c + 1] == solved[r][c + 2]:
                return False

    for c in range(n):
        col = [solved[r][c] for r in range(n)]
        if col.count(SUN) != half or col.count(MOON) != half:
            return False
        for r in range(n - 2):
            if col[r] == col[r + 1] == col[r + 2]:
                return False

    for (r1, c1), (r2, c2), kind in puzzle.edges:
        if kind == "=" and solved[r1][c1] != solved[r2][c2]:
            return False
        if kind == "x" and solved[r1][c1] == solved[r2][c2]:
            return False

    return True


def format_board(grid: Grid) -> str:
    glyph = {SUN: "S", MOON: "M", EMPTY: "."}
    return "\n".join(" ".join(glyph.get(ch, ch) for ch in row) for row in grid)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Tango puzzle from a file or stdin."
    )
    parser.add_argument("file", nargs="?", help="Path to puzzle file (stdin if omitted).")
    parser.add_argument(
        "--format",
        choices=("board", "plain", "json"),
        default="board",
        help="Output format (default: board).",
    )
    parser.add_argument("--all", action="store_true", dest="find_all", help="Find up to 100 solutions.")
    args = parser.parse_args(argv)

    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    try:
        puzzle = parse_puzzle(text)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    sols = solve(puzzle, max_solutions=100 if args.find_all else 2)
    if not sols:
        print("No solution found.", file=sys.stderr)
        return 1

    if args.format == "json":
        print(
            json.dumps(
                {"size": puzzle.size, "unique": len(sols) == 1, "solutions": sols},
                indent=2,
            )
        )
        return 0

    to_show = sols if args.find_all else sols[:1]
    for i, sol in enumerate(to_show, start=1):
        if len(to_show) > 1:
            print(f"--- Solution {i} ---")
        if args.format == "plain":
            print("\n".join("".join(row) for row in sol))
        else:
            print(format_board(sol))

    if not args.find_all and len(sols) > 1:
        print(
            "\nNote: Multiple valid solutions exist for this grid (run with --all to inspect).",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
