#!/usr/bin/env python3
"""Solver for LinkedIn Sumbreak puzzles.

Rules:
- Small grid filled with numbered tiles, optional operator tiles (+k, xk/×k/*k, -k),
  and optional empty cells (. or _).
- Valid orthogonal moves (Up/Down/Left/Right only; no diagonals, no jumping empty gaps,
  no sliding/gravity):
  - Drag a number tile `a` onto an orthogonally adjacent equal number tile `a`:
    target becomes `a + a`, source becomes empty.
  - Drag a number tile `n` onto an orthogonally adjacent operator tile, or an operator
    tile onto an orthogonally adjacent number tile:
    - `+k`: target becomes `n + k`, source becomes empty.
    - `xk` / `×k` / `*k`: target becomes `n * k`, source becomes empty.
    - `-k`: target becomes `n - k`, source becomes empty.
    Operator tiles cannot be merged onto other operator tiles.
- Empty spaces remain empty.
- Goal: reduce the board by merging until only 1 numbered tile remains, maximizing
  its final value (or reaching a specified target value).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

OpTile = Tuple[str, int]
Cell = Union[None, int, OpTile]
Grid = List[List[Cell]]
Coord = Tuple[int, int]
Move = Tuple[Coord, Coord]  # ((from_r, from_c), (to_r, to_c)), 0-indexed
State = Tuple[Cell, ...]

_OP_RE = re.compile(r"^([+\-xX×*])(\d+)$")
_INT_RE = re.compile(r"^\d+$")
_DIRS: Tuple[Tuple[int, int, str], ...] = (
    (-1, 0, "U"),
    (1, 0, "D"),
    (0, -1, "L"),
    (0, 1, "R"),
)
_DIR_MAP: Dict[Tuple[int, int], str] = {(dr, dc): name for dr, dc, name in _DIRS}
_DEFAULT_MAX_ALL_OPTIMAL = 20


def _is_number_tile(cell: Cell) -> bool:
    return isinstance(cell, int) and not isinstance(cell, bool)


def _parse_token(token: str) -> Cell:
    """Parse a single cell token from plain text or JSON string input.

    In text input:
    - `.` or `_` -> empty cell (`None`)
    - `+k`, `-k`, `xk`, `Xk`, `×k`, `*k` -> operator tile `(op, k)`
    - non-negative integer digits -> number tile `int`
    """
    tok = token.strip()
    if tok in (".", "_"):
        return None

    op_match = _OP_RE.match(tok)
    if op_match:
        raw_op, num_str = op_match.groups()
        op = "*" if raw_op in ("x", "X", "×", "*") else raw_op
        return (op, int(num_str))

    if _INT_RE.match(tok):
        return int(tok)

    raise ValueError(f"Invalid cell token: {token!r}")


def _parse_json_cell(value: Any) -> Cell:
    """Parse a single cell value from JSON input.

    JSON integers (including negative integers) are number tiles.
    JSON strings are parsed using the same token rules as plain text.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"Boolean is not a valid cell value: {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        if value.strip() == "":
            return None
        return _parse_token(value)
    raise ValueError(f"Invalid JSON cell value: {value!r}")


def parse_grid(text: str) -> Grid:
    """Parse a Sumbreak grid from plain text or JSON (`{\"grid\": [...]}`).

    Plain text accepts space- or comma-separated rows with:
    - integers (number tiles)
    - operator tokens (`+k`, `xk`, `×k`, `*k`, `-k`)
    - `.` or `_` for empty cells
    """
    stripped = text.strip()
    if not stripped:
        raise ValueError("Input grid is empty.")

    grid: Grid = []
    if stripped.startswith("{"):
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON input: {exc}") from exc

        if not isinstance(payload, dict) or "grid" not in payload:
            raise ValueError('JSON input must be an object with a "grid" key.')
        raw_grid = payload["grid"]
        if not isinstance(raw_grid, list) or not raw_grid:
            raise ValueError('"grid" must be a non-empty list of rows.')

        for r, row in enumerate(raw_grid):
            if not isinstance(row, list):
                raise ValueError(f"Row {r + 1} in JSON grid must be a list.")
            grid.append([_parse_json_cell(cell) for cell in row])
    else:
        raw_lines = [line.strip() for line in stripped.splitlines() if line.strip()]
        for line in raw_lines:
            if "," in line:
                tokens = [tok.strip() for tok in line.split(",") if tok.strip()]
            else:
                tokens = line.split()
            grid.append([_parse_token(tok) for tok in tokens])

    validate_grid(grid)
    return grid


def validate_grid(grid: Grid) -> None:
    """Validate that grid is rectangular, non-empty, and has at least one tile."""
    if not grid:
        raise ValueError("Grid cannot be empty.")

    cols = len(grid[0])
    if cols == 0:
        raise ValueError("Grid rows cannot be empty.")

    tile_count = 0
    for r, row in enumerate(grid):
        if len(row) != cols:
            raise ValueError(
                f"Grid must be rectangular, but row {r + 1} has {len(row)} columns "
                f"(expected {cols})."
            )
        for c, cell in enumerate(row):
            if cell is None:
                continue
            if _is_number_tile(cell):
                tile_count += 1
            elif (
                isinstance(cell, tuple)
                and len(cell) == 2
                and cell[0] in ("+", "*", "-")
                and isinstance(cell[1], int)
                and not isinstance(cell[1], bool)
            ):
                tile_count += 1
            else:
                raise ValueError(f"Invalid cell value at ({r}, {c}): {cell!r}")

    if tile_count == 0:
        raise ValueError("Grid must contain at least 1 tile.")


def format_cell(cell: Cell) -> str:
    """Format a cell for display."""
    if cell is None:
        return "."
    if isinstance(cell, tuple):
        op, k = cell
        return f"x{k}" if op == "*" else f"{op}{k}"
    return str(cell)


def apply_move(src: Cell, tgt: Cell) -> Optional[int]:
    """Return resulting target value for dragging `src` onto `tgt`, or None if illegal."""
    if _is_number_tile(src) and _is_number_tile(tgt):
        assert isinstance(src, int) and isinstance(tgt, int)
        return src + tgt if src == tgt else None

    if _is_number_tile(src) and isinstance(tgt, tuple):
        assert isinstance(src, int)
        op, k = tgt
        num = src
    elif isinstance(src, tuple) and _is_number_tile(tgt):
        assert isinstance(tgt, int)
        op, k = src
        num = tgt
    else:
        return None

    if op == "+":
        return num + k
    if op == "*":
        return num * k
    if op == "-":
        return num - k
    return None


def _build_adjacency(rows: int, cols: int) -> Tuple[List[List[int]], List[int]]:
    """Precompute orthogonal neighbor index lists and bitmasks."""
    total = rows * cols
    neighbors: List[List[int]] = [[] for _ in range(total)]
    adj_masks: List[int] = [0] * total

    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            for dr, dc, _ in _DIRS:
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    nidx = nr * cols + nc
                    neighbors[idx].append(nidx)
                    adj_masks[idx] |= 1 << nidx

    return neighbors, adj_masks


def _is_connected(occ: int, adj_masks: List[int]) -> bool:
    """Return True iff occupied cells in bitmask `occ` form 1 orthogonal component."""
    if occ == 0:
        return False
    start = occ & -occ
    seen = start
    frontier = start
    while frontier:
        nxt = 0
        bits = frontier
        while bits:
            lsb = bits & -bits
            bits ^= lsb
            nxt |= adj_masks[lsb.bit_length() - 1]
        frontier = nxt & occ & ~seen
        seen |= frontier
    return seen == occ


def _odd_signed_part(n: int) -> int:
    """Strip factors of 2 from `n`, preserving sign (0 stays 0)."""
    if n == 0:
        return 0
    while (n & 1) == 0:
        n >>= 1
    return n


def _is_no_op_mergeable(state: State, occ: int, target: Optional[int]) -> bool:
    """Exact necessary condition when no operator tiles remain.

    Merging equal numbers (a, a) -> 2a preserves sign and odd part, and preserves
    total sum. Thus all remaining numbers must share the same signed odd part `s`,
    and if `s != 0`, `total // s` must be a positive power of 2.
    """
    total = 0
    common_s: Optional[int] = None
    bits = occ
    while bits:
        lsb = bits & -bits
        bits ^= lsb
        val = state[lsb.bit_length() - 1]
        assert isinstance(val, int)
        s = _odd_signed_part(val)
        if common_s is None:
            common_s = s
        elif s != common_s:
            return False
        total += val

    if common_s is None:
        return False

    if common_s == 0:
        return target is None or target == 0

    if target is not None and total != target:
        return False

    quot = total // common_s
    return quot > 0 and (quot & (quot - 1)) == 0


def _iter_moves(
    state: State,
    occ: int,
    neighbors: List[List[int]],
    rows: int,
    cols: int,
) -> List[Tuple[int, int, int, State]]:
    """Generate all legal moves as `(src_idx, tgt_idx, new_val, next_state)`."""
    moves: List[Tuple[int, int, int, State]] = []
    bits = occ
    while bits:
        lsb = bits & -bits
        bits ^= lsb
        src_idx = lsb.bit_length() - 1
        src = state[src_idx]
        for tgt_idx in neighbors[src_idx]:
            tgt = state[tgt_idx]
            if tgt is None:
                continue
            new_val = apply_move(src, tgt)
            if new_val is None:
                continue
            nxt = list(state)
            nxt[src_idx] = None
            nxt[tgt_idx] = new_val
            moves.append((src_idx, tgt_idx, new_val, tuple(nxt)))
    return moves


def _idx_to_move(src_idx: int, tgt_idx: int, cols: int) -> Move:
    return (divmod(src_idx, cols), divmod(tgt_idx, cols))


def solve(
    grid: Grid,
    target: Optional[int] = None,
    max_solutions: int = 1,
) -> Tuple[Optional[int], List[List[Move]]]:
    """Solve a Sumbreak puzzle.

    Returns `(final_value, solutions)` where each solution is a list of moves
    `((from_r, from_c), (to_r, to_c))` in 0-indexed coordinates.
    If unsolvable (or `target` is unreachable), returns `(None, [])`.
    """
    validate_grid(grid)
    if max_solutions < 1:
        raise ValueError("max_solutions must be at least 1.")

    rows = len(grid)
    cols = len(grid[0])
    neighbors, adj_masks = _build_adjacency(rows, cols)

    initial_list: List[Cell] = [cell for row in grid for cell in row]
    initial_state: State = tuple(initial_list)
    initial_occ = 0
    initial_count = 0
    initial_ops = 0
    for idx, cell in enumerate(initial_state):
        if cell is not None:
            initial_occ |= 1 << idx
            initial_count += 1
            if isinstance(cell, tuple):
                initial_ops += 1

    if not _is_connected(initial_occ, adj_masks):
        return None, []

    if initial_count == 1:
        only_cell = initial_state[initial_occ.bit_length() - 1]
        if not _is_number_tile(only_cell):
            return None, []
        assert isinstance(only_cell, int)
        if target is not None and only_cell != target:
            return None, []
        return only_cell, [[]]

    if initial_ops == 0 and not _is_no_op_mergeable(initial_state, initial_occ, target):
        return None, []

    if target is not None:
        return _solve_target(
            initial_state,
            initial_occ,
            initial_count,
            initial_ops,
            target,
            max_solutions,
            neighbors,
            adj_masks,
            rows,
            cols,
        )

    return _solve_maximize(
        initial_state,
        initial_occ,
        initial_count,
        initial_ops,
        max_solutions,
        neighbors,
        adj_masks,
        rows,
        cols,
    )


def _solve_target(
    initial_state: State,
    initial_occ: int,
    initial_count: int,
    initial_ops: int,
    target: int,
    max_solutions: int,
    neighbors: List[List[int]],
    adj_masks: List[int],
    rows: int,
    cols: int,
) -> Tuple[Optional[int], List[List[Move]]]:
    """Early-stopping DFS to find up to `max_solutions` paths ending at `target`."""
    dead: Set[State] = set()
    solutions: List[List[Move]] = []
    path: List[Move] = []

    def dfs(state: State, occ: int, count: int, ops: int) -> bool:
        if len(solutions) >= max_solutions:
            return False
        if state in dead:
            return False
        if count == 1:
            only_cell = state[occ.bit_length() - 1]
            if _is_number_tile(only_cell) and only_cell == target:
                solutions.append(list(path))
                return True
            dead.add(state)
            return False
        if ops == 0 and not _is_no_op_mergeable(state, occ, target):
            dead.add(state)
            return False

        found = False
        for src_idx, tgt_idx, _, next_state in _iter_moves(
            state, occ, neighbors, rows, cols
        ):
            next_occ = occ ^ (1 << src_idx)
            if not _is_connected(next_occ, adj_masks):
                continue
            next_ops = ops - (
                1 if isinstance(state[src_idx], tuple) or isinstance(state[tgt_idx], tuple) else 0
            )
            path.append(_idx_to_move(src_idx, tgt_idx, cols))
            if dfs(next_state, next_occ, count - 1, next_ops):
                found = True
            path.pop()
            if len(solutions) >= max_solutions:
                return found

        if not found:
            dead.add(state)
        return found

    dfs(initial_state, initial_occ, initial_count, initial_ops)
    if not solutions:
        return None, []
    return target, solutions


def _solve_maximize(
    initial_state: State,
    initial_occ: int,
    initial_count: int,
    initial_ops: int,
    max_solutions: int,
    neighbors: List[List[int]],
    adj_masks: List[int],
    rows: int,
    cols: int,
) -> Tuple[Optional[int], List[List[Move]]]:
    """Memoized exact DFS maximizing the final single-tile value."""
    memo_best: Dict[State, Optional[int]] = {}

    def best_value(state: State, occ: int, count: int, ops: int) -> Optional[int]:
        if state in memo_best:
            return memo_best[state]
        if count == 1:
            only_cell = state[occ.bit_length() - 1]
            val: Optional[int] = only_cell if _is_number_tile(only_cell) else None
            memo_best[state] = val
            return val
        if ops == 0 and not _is_no_op_mergeable(state, occ, None):
            memo_best[state] = None
            return None

        best: Optional[int] = None
        for src_idx, tgt_idx, _, next_state in _iter_moves(
            state, occ, neighbors, rows, cols
        ):
            next_occ = occ ^ (1 << src_idx)
            if not _is_connected(next_occ, adj_masks):
                continue
            next_ops = ops - (
                1 if isinstance(state[src_idx], tuple) or isinstance(state[tgt_idx], tuple) else 0
            )
            cand = best_value(next_state, next_occ, count - 1, next_ops)
            if cand is not None and (best is None or cand > best):
                best = cand

        memo_best[state] = best
        return best

    optimal = best_value(initial_state, initial_occ, initial_count, initial_ops)
    if optimal is None:
        return None, []

    solutions: List[List[Move]] = []
    path: List[Move] = []

    def reconstruct(state: State, occ: int, count: int) -> None:
        if len(solutions) >= max_solutions:
            return
        if count == 1:
            solutions.append(list(path))
            return

        for src_idx, tgt_idx, _, next_state in _iter_moves(
            state, occ, neighbors, rows, cols
        ):
            next_occ = occ ^ (1 << src_idx)
            if not _is_connected(next_occ, adj_masks):
                continue
            if memo_best.get(next_state) != optimal:
                continue
            path.append(_idx_to_move(src_idx, tgt_idx, cols))
            reconstruct(next_state, next_occ, count - 1)
            path.pop()
            if len(solutions) >= max_solutions:
                return

    reconstruct(initial_state, initial_occ, initial_count)
    return optimal, solutions


def replay_solution(grid: Grid, moves: Sequence[Move]) -> Tuple[int, Coord]:
    """Independently replay `moves` on `grid` and return `(final_value, final_pos)`.

    Raises `ValueError` if any move is invalid or the final board does not have
    exactly 1 numbered tile remaining.
    """
    validate_grid(grid)
    rows = len(grid)
    cols = len(grid[0])
    board: Grid = [list(row) for row in grid]

    for step, ((sr, sc), (tr, tc)) in enumerate(moves, start=1):
        if not (0 <= sr < rows and 0 <= sc < cols):
            raise ValueError(f"Move {step}: source ({sr}, {sc}) is out of bounds.")
        if not (0 <= tr < rows and 0 <= tc < cols):
            raise ValueError(f"Move {step}: target ({tr}, {tc}) is out of bounds.")
        if abs(sr - tr) + abs(sc - tc) != 1:
            raise ValueError(
                f"Move {step}: ({sr}, {sc}) -> ({tr}, {tc}) is not orthogonally adjacent."
            )
        src = board[sr][sc]
        tgt = board[tr][tc]
        if src is None or tgt is None:
            raise ValueError(
                f"Move {step}: cannot move involving empty cell "
                f"({sr}, {sc})={format_cell(src)!r}, ({tr}, {tc})={format_cell(tgt)!r}."
            )
        result = apply_move(src, tgt)
        if result is None:
            raise ValueError(
                f"Move {step}: illegal merge {format_cell(src)!r} -> {format_cell(tgt)!r}."
            )
        board[sr][sc] = None
        board[tr][tc] = result

    remaining: List[Tuple[int, Coord]] = []
    for r in range(rows):
        for c in range(cols):
            cell = board[r][c]
            if cell is not None:
                if not _is_number_tile(cell):
                    raise ValueError(
                        f"Final board contains non-number tile {format_cell(cell)!r} "
                        f"at ({r}, {c})."
                    )
                assert isinstance(cell, int)
                remaining.append((cell, (r, c)))

    if len(remaining) != 1:
        raise ValueError(
            f"Expected exactly 1 tile remaining after replay, found {len(remaining)}."
        )
    return remaining[0]


def verify_solution(
    grid: Grid,
    moves: Sequence[Move],
    expected_value: Optional[int] = None,
) -> bool:
    """Independently verify that `moves` legally solves `grid` to a single tile."""
    try:
        final_value, _ = replay_solution(grid, moves)
    except ValueError:
        return False
    if expected_value is not None and final_value != expected_value:
        return False
    return True


def _format_board(board: Grid) -> str:
    str_grid = [[format_cell(cell) for cell in row] for row in board]
    width = max(len(tok) for row in str_grid for tok in row)
    return "\n".join(" ".join(tok.rjust(width) for tok in row) for row in str_grid)


def _describe_move(src: Cell, tgt: Cell, result: int) -> str:
    if isinstance(tgt, tuple):
        op, k = tgt
        sym = "×" if op == "*" else op
        return f"{format_cell(src)} {sym} {k} = {result}"
    return f"{format_cell(src)} + {format_cell(tgt)} = {result}"


def _format_move_line(
    step_num: int,
    move: Move,
    src: Cell,
    tgt: Cell,
    result: int,
    offset: int,
) -> str:
    (sr, sc), (tr, tc) = move
    direction = _DIR_MAP[(tr - sr, tc - sc)]
    expr = _describe_move(src, tgt, result)
    return (
        f"{step_num}. ({sr + offset}, {sc + offset}) -> "
        f"({tr + offset}, {tc + offset}) [{direction}]: {expr}"
    )


def format_steps(
    grid: Grid,
    moves: Sequence[Move],
    one_indexed: bool = True,
) -> str:
    """Render initial board, each step with resulting board, and final summary."""
    offset = 1 if one_indexed else 0
    label = "1-indexed" if one_indexed else "0-indexed"
    board: Grid = [list(row) for row in grid]
    lines: List[str] = ["Initial board:", _format_board(board)]

    for step, move in enumerate(moves, start=1):
        (sr, sc), (tr, tc) = move
        src = board[sr][sc]
        tgt = board[tr][tc]
        result = apply_move(src, tgt)
        assert result is not None
        board[sr][sc] = None
        board[tr][tc] = result
        lines.append("")
        lines.append(
            f"Step {_format_move_line(step, move, src, tgt, result, offset)}"
        )
        lines.append(_format_board(board))

    final_value, (fr, fc) = replay_solution(grid, moves)
    move_word = "move" if len(moves) == 1 else "moves"
    lines.append("")
    lines.append(
        f"Final value: {final_value} at ({fr + offset}, {fc + offset}) "
        f"[{label}] ({len(moves)} {move_word})"
    )
    return "\n".join(lines)


def format_moves(
    grid: Grid,
    moves: Sequence[Move],
    one_indexed: bool = True,
) -> str:
    """Render a compact move list followed by the final value summary."""
    offset = 1 if one_indexed else 0
    label = "1-indexed" if one_indexed else "0-indexed"
    board: Grid = [list(row) for row in grid]
    lines: List[str] = []

    for step, move in enumerate(moves, start=1):
        (sr, sc), (tr, tc) = move
        src = board[sr][sc]
        tgt = board[tr][tc]
        result = apply_move(src, tgt)
        assert result is not None
        board[sr][sc] = None
        board[tr][tc] = result
        lines.append(_format_move_line(step, move, src, tgt, result, offset))

    final_value, (fr, fc) = replay_solution(grid, moves)
    lines.append(
        f"Final value: {final_value} at ({fr + offset}, {fc + offset}) [{label}]"
    )
    return "\n".join(lines)


def _solution_to_json(
    grid: Grid,
    moves: Sequence[Move],
    offset: int,
) -> Dict[str, Any]:
    board: Grid = [list(row) for row in grid]
    move_items: List[Dict[str, Any]] = []
    for (sr, sc), (tr, tc) in moves:
        src = board[sr][sc]
        tgt = board[tr][tc]
        result = apply_move(src, tgt)
        assert result is not None
        board[sr][sc] = None
        board[tr][tc] = result
        move_items.append(
            {
                "from": [sr + offset, sc + offset],
                "to": [tr + offset, tc + offset],
                "direction": _DIR_MAP[(tr - sr, tc - sc)],
                "source": format_cell(src),
                "target": format_cell(tgt),
                "result": result,
            }
        )
    final_value, (fr, fc) = replay_solution(grid, moves)
    return {
        "final_value": final_value,
        "final_position": [fr + offset, fc + offset],
        "moves": move_items,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Sumbreak puzzle from a file or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a puzzle text/JSON file. Reads from stdin if omitted.",
    )
    parser.add_argument(
        "--format",
        choices=("steps", "moves", "json"),
        default="steps",
        help="Output format (default: steps).",
    )
    parser.add_argument(
        "--zero-indexed",
        action="store_true",
        help="Use 0-indexed coordinates instead of 1-indexed.",
    )
    parser.add_argument(
        "--target",
        type=int,
        default=None,
        help="Stop early once a 1-tile solution with this exact value is found.",
    )
    parser.add_argument(
        "--all-optimal",
        action="store_true",
        help=f"List multiple optimal sequences (capped at {_DEFAULT_MAX_ALL_OPTIMAL}).",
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

    max_solutions = _DEFAULT_MAX_ALL_OPTIMAL if args.all_optimal else 1
    final_value, solutions = solve(
        grid, target=args.target, max_solutions=max_solutions
    )

    if final_value is None or not solutions:
        if args.target is not None:
            print(f"No solution found reaching target {args.target}.", file=sys.stderr)
        else:
            print("No solution found.", file=sys.stderr)
        return 1

    one_indexed = not args.zero_indexed
    offset = 1 if one_indexed else 0

    if args.format == "json":
        json_solutions = [
            _solution_to_json(grid, sol, offset) for sol in solutions
        ]
        payload = {
            "rows": len(grid),
            "cols": len(grid[0]),
            "final_value": final_value,
            "final_position": json_solutions[0]["final_position"],
            "target": args.target,
            "one_indexed": one_indexed,
            "solutions": json_solutions,
        }
        print(json.dumps(payload, indent=2))
        return 0

    for i, sol in enumerate(solutions, start=1):
        if len(solutions) > 1:
            if i > 1:
                print()
            print(f"--- Solution {i} ---")
        if args.format == "moves":
            print(format_moves(grid, sol, one_indexed=one_indexed))
        else:
            print(format_steps(grid, sol, one_indexed=one_indexed))

    if args.all_optimal and len(solutions) == _DEFAULT_MAX_ALL_OPTIMAL:
        print(
            f"\nNote: Output capped at {_DEFAULT_MAX_ALL_OPTIMAL} solutions.",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
