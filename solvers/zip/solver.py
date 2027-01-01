#!/usr/bin/env python3
"""Solver for LinkedIn Zip puzzles.

Rules:
- Rectangular R x C grid with numbered waypoint cells 1, 2, ..., K (K >= 2).
- Start at 1, move orthogonally (Up/Down/Left/Right only), and visit every cell
  on the grid exactly once (Hamiltonian path).
- Pass through waypoints in strict ascending order: 1 -> 2 -> ... -> K.
- End at K after visiting all cells.
- Optional walls between adjacent cells cannot be crossed.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

Cell = Tuple[int, int]  # (row, col), 0-indexed
Wall = Tuple[Cell, Cell]  # Canonicalized undirected edge: c1 < c2
Solution = List[Cell]  # Ordered path from waypoint 1 to waypoint K


@dataclass(frozen=True)
class Puzzle:
    """Validated LinkedIn Zip puzzle definition (0-indexed internally)."""

    rows: int
    cols: int
    numbers: Dict[int, Cell]
    walls: FrozenSet[Wall]


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _canonical_wall(a: Cell, b: Cell) -> Wall:
    return (a, b) if a < b else (b, a)


def validate_puzzle(puzzle: Puzzle) -> None:
    """Validate grid dimensions, waypoints, and wall edges."""
    if not _is_strict_int(puzzle.rows) or not _is_strict_int(puzzle.cols):
        raise ValueError("Grid dimensions 'rows' and 'cols' must be integers.")
    if puzzle.rows < 1 or puzzle.cols < 1:
        raise ValueError(
            f"Grid dimensions must be positive, got {puzzle.rows}x{puzzle.cols}."
        )

    if len(puzzle.numbers) < 2:
        raise ValueError(
            f"Puzzle must contain at least 2 numbered waypoints (1..K, K >= 2), "
            f"found {len(puzzle.numbers)}."
        )

    keys = set(puzzle.numbers.keys())
    if not all(_is_strict_int(k) for k in keys):
        raise ValueError("Waypoint numbers must be integers.")
    if 1 not in keys:
        raise ValueError("Puzzle must include starting waypoint 1.")

    max_k = max(keys)
    expected = set(range(1, max_k + 1))
    if keys != expected:
        missing = sorted(expected - keys)
        extra = sorted(keys - expected)
        raise ValueError(
            f"Waypoints must be contiguous integers 1..{max_k}; "
            f"missing={missing}, invalid={extra}."
        )

    seen_cells: Dict[Cell, int] = {}
    for num in sorted(puzzle.numbers):
        r, c = puzzle.numbers[num]
        if not (_is_strict_int(r) and _is_strict_int(c)):
            raise ValueError(f"Waypoint {num} coordinates must be integers.")
        if not (0 <= r < puzzle.rows and 0 <= c < puzzle.cols):
            raise ValueError(
                f"Waypoint {num} at ({r}, {c}) is out of bounds for "
                f"{puzzle.rows}x{puzzle.cols} grid."
            )
        if (r, c) in seen_cells:
            raise ValueError(
                f"Cell ({r}, {c}) is assigned to both waypoint "
                f"{seen_cells[(r, c)]} and {num}."
            )
        seen_cells[(r, c)] = num

    for (r1, c1), (r2, c2) in puzzle.walls:
        if not (
            0 <= r1 < puzzle.rows
            and 0 <= c1 < puzzle.cols
            and 0 <= r2 < puzzle.rows
            and 0 <= c2 < puzzle.cols
        ):
            raise ValueError(
                f"Wall between ({r1}, {c1}) and ({r2}, {c2}) is out of bounds for "
                f"{puzzle.rows}x{puzzle.cols} grid."
            )
        if abs(r1 - r2) + abs(c1 - c2) != 1:
            raise ValueError(
                f"Wall cells ({r1}, {c1}) and ({r2}, {c2}) must be orthogonally adjacent."
            )


def _parse_coord(raw: object, label: str, offset: int) -> Cell:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise ValueError(f"{label} must be a 2-element [row, col] coordinate.")
    r, c = raw
    if not (_is_strict_int(r) and _is_strict_int(c)):
        raise ValueError(f"{label} coordinates must be integers.")
    return (r - offset, c - offset)


def parse_json(text: str) -> Puzzle:
    """Parse a Zip puzzle from JSON format.

    Schema:
        {
          "rows": R,
          "cols": C,
          "numbers": {"1": [r, c], "2": [r, c], ...},
          "walls": [[[r1, c1], [r2, c2]], ...],   # optional
          "one_indexed": false                     # optional (default false)
        }
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON input: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON puzzle input must be an object.")

    for field in ("rows", "cols", "numbers"):
        if field not in data:
            raise ValueError(f"Missing required JSON field '{field}'.")

    rows = data["rows"]
    cols = data["cols"]
    one_indexed = data.get("one_indexed", False)
    if not isinstance(one_indexed, bool):
        raise ValueError("JSON field 'one_indexed' must be a boolean.")
    offset = 1 if one_indexed else 0

    raw_numbers = data["numbers"]
    if not isinstance(raw_numbers, dict):
        raise ValueError("JSON field 'numbers' must be an object mapping waypoint to [row, col].")

    numbers: Dict[int, Cell] = {}
    for key, value in raw_numbers.items():
        try:
            num = int(key)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid waypoint key '{key}'; must be an integer.") from exc
        if str(num) != str(key).strip():
            raise ValueError(f"Invalid waypoint key '{key}'; must be a canonical integer.")
        if num in numbers:
            raise ValueError(f"Duplicate waypoint number {num}.")
        numbers[num] = _parse_coord(value, f"Waypoint {num}", offset)

    raw_walls = data.get("walls", [])
    if not isinstance(raw_walls, list):
        raise ValueError("JSON field 'walls' must be a list of cell pairs.")

    walls: Set[Wall] = set()
    for i, entry in enumerate(raw_walls):
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError(f"Wall entry {i} must be a pair of coordinates [[r1, c1], [r2, c2]].")
        a = _parse_coord(entry[0], f"Wall {i} first cell", offset)
        b = _parse_coord(entry[1], f"Wall {i} second cell", offset)
        walls.add(_canonical_wall(a, b))

    puzzle = Puzzle(rows=rows, cols=cols, numbers=numbers, walls=frozenset(walls))
    validate_puzzle(puzzle)
    return puzzle


def parse_text(text: str) -> Puzzle:
    """Parse a Zip puzzle from plain text format.

    Format:
        Rows of space-separated tokens ('.' or '0' for empty, positive int for waypoint).
        Optional blank line followed by 'walls:' and lines of 'r1 c1 r2 c2'
        (1-indexed orthogonally adjacent cells).
    """
    lines = text.splitlines()
    grid_lines: List[str] = []
    wall_lines: List[str] = []
    in_walls = False

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        if not in_walls and stripped.lower() == "walls:":
            in_walls = True
            continue
        if in_walls:
            wall_lines.append(stripped)
        else:
            grid_lines.append(stripped)

    if not grid_lines:
        raise ValueError("Input grid is empty.")

    numbers: Dict[int, Cell] = {}
    cols: Optional[int] = None

    for r, line in enumerate(grid_lines):
        tokens = line.split()
        if cols is None:
            cols = len(tokens)
        elif len(tokens) != cols:
            raise ValueError(
                f"Grid must be rectangular: row 1 has {cols} columns, "
                f"but row {r + 1} has {len(tokens)} columns."
            )

        for c, tok in enumerate(tokens):
            if tok in (".", "0"):
                continue
            try:
                num = int(tok)
            except ValueError as exc:
                raise ValueError(
                    f"Invalid token '{tok}' at row {r + 1}, col {c + 1}; "
                    f"expected '.', '0', or a positive integer waypoint."
                ) from exc
            if num < 1:
                raise ValueError(
                    f"Waypoint numbers must be positive integers, got {num} "
                    f"at row {r + 1}, col {c + 1}."
                )
            if num in numbers:
                pr, pc = numbers[num]
                raise ValueError(
                    f"Duplicate waypoint {num} at ({r + 1}, {c + 1}) "
                    f"and ({pr + 1}, {pc + 1})."
                )
            numbers[num] = (r, c)

    rows = len(grid_lines)
    assert cols is not None

    walls: Set[Wall] = set()
    for line in wall_lines:
        parts = line.split()
        if len(parts) != 4:
            raise ValueError(
                f"Invalid wall line '{line}'; expected 4 integers 'r1 c1 r2 c2' (1-indexed)."
            )
        try:
            r1, c1, r2, c2 = (int(p) for p in parts)
        except ValueError as exc:
            raise ValueError(
                f"Invalid wall line '{line}'; all 4 coordinates must be integers."
            ) from exc
        walls.add(_canonical_wall((r1 - 1, c1 - 1), (r2 - 1, c2 - 1)))

    puzzle = Puzzle(rows=rows, cols=cols, numbers=numbers, walls=frozenset(walls))
    validate_puzzle(puzzle)
    return puzzle


def parse_puzzle(text: str) -> Puzzle:
    """Auto-detect JSON or plain text format and parse a Zip puzzle."""
    stripped = text.strip()
    if not stripped:
        raise ValueError("Input puzzle is empty.")
    if stripped.startswith("{"):
        return parse_json(stripped)
    return parse_text(stripped)


def _reachable_mask(start_mask: int, allowed_mask: int, adj_mask: List[int]) -> int:
    """Return bitmask of all cells reachable from start_mask within allowed_mask."""
    frontier = start_mask & allowed_mask
    seen = frontier
    while frontier:
        nxt = 0
        bits = frontier
        while bits:
            lsb = bits & -bits
            u = lsb.bit_length() - 1
            bits ^= lsb
            nxt |= adj_mask[u]
        frontier = nxt & allowed_mask & ~seen
        seen |= frontier
    return seen


def solve(puzzle: Puzzle, max_solutions: int = 2) -> List[Solution]:
    """Solve a LinkedIn Zip puzzle and return up to `max_solutions` Hamiltonian paths."""
    validate_puzzle(puzzle)
    if max_solutions <= 0:
        return []

    rows = puzzle.rows
    cols = puzzle.cols
    total = rows * cols
    max_k = len(puzzle.numbers)

    def idx_of(r: int, c: int) -> int:
        return r * cols + c

    start_cell = idx_of(*puzzle.numbers[1])
    end_cell = idx_of(*puzzle.numbers[max_k])

    # Bipartite parity check: every orthogonal move flips (r + c) & 1.
    start_parity = (puzzle.numbers[1][0] + puzzle.numbers[1][1]) & 1
    end_parity = (puzzle.numbers[max_k][0] + puzzle.numbers[max_k][1]) & 1
    if (start_parity ^ end_parity) != ((total - 1) & 1):
        return []

    pos_of = [0] * (max_k + 1)
    for num, (r, c) in puzzle.numbers.items():
        pos_of[num] = idx_of(r, c)

    coords: List[Cell] = [(i // cols, i % cols) for i in range(total)]

    adj: List[List[int]] = [[] for _ in range(total)]
    adj_mask: List[int] = [0] * total
    walls = puzzle.walls
    for r in range(rows):
        for c in range(cols):
            u = idx_of(r, c)
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    if _canonical_wall((r, c), (nr, nc)) not in walls:
                        v = idx_of(nr, nc)
                        adj[u].append(v)
                        adj_mask[u] |= 1 << v

    # deg_in_u[v] tracks the number of currently UNVISITED neighbors of v.
    deg_in_u = [len(adj[u]) for u in range(total)]
    all_mask = (1 << total) - 1
    end_bit = 1 << end_cell

    # Mark start_cell visited.
    unvisited = all_mask ^ (1 << start_cell)
    for nb in adj[start_cell]:
        deg_in_u[nb] -= 1

    # blocked_mask contains all waypoints with number > next_num.
    initial_blocked = 0
    for k in range(3, max_k + 1):
        initial_blocked |= 1 << pos_of[k]

    path_idx: List[int] = [start_cell]
    solutions: List[Solution] = []

    def dfs(
        curr: int,
        rem: int,
        next_num: int,
        unvis: int,
        blocked: int,
    ) -> None:
        if len(solutions) >= max_solutions:
            return

        if rem == 1:
            if next_num == max_k and (adj_mask[curr] & end_bit):
                path_idx.append(end_cell)
                solutions.append([coords[i] for i in path_idx])
                path_idx.pop()
            return

        # end_cell cannot be entered until rem == 1, so it must have >= 1 neighbor in U.
        if deg_in_u[end_cell] == 0:
            return

        curr_adj = adj_mask[curr]
        forced = -1

        # Dead-end degree pruning on all unvisited non-final cells.
        bits = unvis ^ end_bit
        while bits:
            lsb = bits & -bits
            v = lsb.bit_length() - 1
            bits ^= lsb
            d = deg_in_u[v]
            if curr_adj & lsb:
                if d == 0:
                    return
                if d == 1:
                    if forced != -1 or (blocked & lsb):
                        return
                    forced = v
            else:
                if d < 2:
                    return

        # Connectivity pruning: all unvisited cells must form a single component.
        if _reachable_mask(end_bit, unvis, adj_mask) != unvis:
            return

        # Waypoint order reachability: next_num must be reachable without crossing > next_num.
        target = pos_of[next_num]
        if next_num < max_k:
            allowed_to_next = unvis & ~blocked
            reach = _reachable_mask(curr_adj & allowed_to_next, allowed_to_next, adj_mask)
            if not (reach & (1 << target)):
                return

        if forced != -1:
            candidates = [forced]
        else:
            cand_mask = curr_adj & unvis & ~blocked & ~end_bit
            if cand_mask == 0:
                return
            tr, tc = coords[target]
            scored: List[Tuple[int, int, int, int]] = []
            while cand_mask:
                lsb = cand_mask & -cand_mask
                v = lsb.bit_length() - 1
                cand_mask ^= lsb
                vr, vc = coords[v]
                # Warnsdorff-like ordering: fewest onward unvisited edges first,
                # then prefer stepping onto / moving closer to the next waypoint.
                scored.append(
                    (
                        deg_in_u[v],
                        0 if v == target else 1,
                        abs(vr - tr) + abs(vc - tc),
                        v,
                    )
                )
            scored.sort()
            candidates = [item[3] for item in scored]

        for nxt in candidates:
            if len(solutions) >= max_solutions:
                return

            next_unvis = unvis ^ (1 << nxt)
            for nb in adj[nxt]:
                deg_in_u[nb] -= 1
            path_idx.append(nxt)

            if nxt == target:
                new_next = next_num + 1
                new_blocked = blocked ^ (1 << pos_of[new_next]) if new_next <= max_k else 0
                dfs(nxt, rem - 1, new_next, next_unvis, new_blocked)
            else:
                dfs(nxt, rem - 1, next_num, next_unvis, blocked)

            path_idx.pop()
            for nb in adj[nxt]:
                deg_in_u[nb] += 1

    dfs(start_cell, total - 1, 2, unvisited, initial_blocked)
    return solutions


def verify_solution(puzzle: Puzzle, path: Sequence[Cell]) -> bool:
    """Independently verify that a path satisfies all LinkedIn Zip rules."""
    total = puzzle.rows * puzzle.cols
    if len(path) != total:
        return False

    max_k = len(puzzle.numbers)
    if path[0] != puzzle.numbers[1] or path[-1] != puzzle.numbers[max_k]:
        return False

    step_of: Dict[Cell, int] = {}
    for i, cell in enumerate(path):
        r, c = cell
        if not (0 <= r < puzzle.rows and 0 <= c < puzzle.cols):
            return False
        if cell in step_of:
            return False
        step_of[cell] = i

    for i in range(total - 1):
        a = path[i]
        b = path[i + 1]
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
            return False
        if _canonical_wall(a, b) in puzzle.walls:
            return False

    prev_step = -1
    for k in range(1, max_k + 1):
        step = step_of[puzzle.numbers[k]]
        if step <= prev_step:
            return False
        prev_step = step

    return True


def format_board(puzzle: Puzzle, path: Sequence[Cell]) -> str:
    """Render the solved grid with step numbers, directional arrows, and walls."""
    rows = puzzle.rows
    cols = puzzle.cols
    total = rows * cols
    width = len(str(total))

    step_of: Dict[Cell, int] = {cell: i + 1 for i, cell in enumerate(path)}
    next_cell: Dict[Cell, Cell] = {path[i]: path[i + 1] for i in range(len(path) - 1)}
    prev_cell: Dict[Cell, Cell] = {path[i + 1]: path[i] for i in range(len(path) - 1)}

    lines: List[str] = []
    for r in range(rows):
        row_parts: List[str] = []
        for c in range(cols):
            cell = (r, c)
            row_parts.append(f"{step_of[cell]:>{width}}")
            if c < cols - 1:
                right = (r, c + 1)
                if next_cell.get(cell) == right:
                    row_parts.append(" → ")
                elif prev_cell.get(cell) == right:
                    row_parts.append(" ← ")
                elif _canonical_wall(cell, right) in puzzle.walls:
                    row_parts.append(" ┃ ")
                else:
                    row_parts.append("   ")
        lines.append("".join(row_parts))

        if r < rows - 1:
            conn_parts: List[str] = []
            for c in range(cols):
                cell = (r, c)
                below = (r + 1, c)
                if next_cell.get(cell) == below:
                    conn_parts.append("↓".rjust(width))
                elif prev_cell.get(cell) == below:
                    conn_parts.append("↑".rjust(width))
                elif _canonical_wall(cell, below) in puzzle.walls:
                    conn_parts.append("━" * width)
                else:
                    conn_parts.append(" " * width)
                if c < cols - 1:
                    conn_parts.append("   ")
            lines.append("".join(conn_parts))

    return "\n".join(lines)


def format_coords(path: Sequence[Cell], one_indexed: bool = True) -> str:
    offset = 1 if one_indexed else 0
    return " -> ".join(f"({r + offset}, {c + offset})" for r, c in path)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Zip puzzle from a file (JSON or text) or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a puzzle file (JSON or plain text). Reads from stdin if omitted.",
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
            print(format_board(puzzle, sol))
            label = "1-indexed" if one_indexed else "0-indexed"
            print(
                f"\nPath (row, col) [{label}]: {format_coords(sol, one_indexed=one_indexed)}"
            )

    if not args.find_all and len(solutions) > 1:
        print(
            "\nNote: Multiple valid solutions exist for this grid (run with --all to inspect).",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
