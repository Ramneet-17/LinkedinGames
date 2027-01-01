"""Bridge between the FastAPI web layer and the six standalone solver modules."""

from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
_SOLVER_CACHE: Dict[str, Any] = {}
LIVE_VIEW_URLS: Dict[str, str] = {
    "queens": "https://www.linkedin.com/games/view/queens/desktop/?skipStartScreen=true",
    "zip": "https://www.linkedin.com/games/view/zip/desktop/?skipStartScreen=true",
    "mini-sudoku": "https://www.linkedin.com/games/view/mini-sudoku/desktop/?skipStartScreen=true",
    "tango": "https://www.linkedin.com/games/view/tango/desktop/?skipStartScreen=true",
}

GAMES: Dict[str, Dict[str, Any]] = {
    "queens": {
        "id": "queens",
        "name": "Queens",
        "tagline": "One crown per row, column, and region. No touching.",
        "url": "https://www.linkedin.com/games/queens",
        "sample_file": "queens/sample.txt",
        "input_hint": (
            "Paste an N×N region grid (compact like AAABB, or space-/comma-separated tokens)."
        ),
        "accent": "#7c5cbf",
    },
    "zip": {
        "id": "zip",
        "name": "Zip",
        "tagline": "Single orthogonal path visiting every cell 1 → K around walls.",
        "url": "https://www.linkedin.com/games/zip",
        "sample_file": "zip/sample.txt",
        "input_hint": (
            "Paste space-separated rows ('.' and waypoint numbers) with optional 'walls:' "
            "section (1-indexed r1 c1 r2 c2), or Zip JSON."
        ),
        "accent": "#0a66c2",
    },
    "mini-sudoku": {
        "id": "mini-sudoku",
        "name": "Mini Sudoku",
        "tagline": "6×6 Sudoku with 2×3 boxes (2 rows tall, 3 columns wide).",
        "url": "https://www.linkedin.com/games/mini-sudoku",
        "sample_file": "mini-sudoku/sample.txt",
        "input_hint": (
            "Paste a 6×6 grid using digits 1–6 and '.' or '0' for blanks. "
            "Box borders (|, -, +) are ignored."
        ),
        "accent": "#057642",
    },
    "patches": {
        "id": "patches",
        "name": "Patches",
        "tagline": "Partition the grid into area & shape-constrained rectangles.",
        "url": "https://www.linkedin.com/games/patches",
        "sample_file": "patches/sample.txt",
        "input_hint": (
            "Paste space-/comma-separated rows with '.' and clues like 4S, 2W, 6T, 4A, "
            "or Patches JSON."
        ),
        "accent": "#c37d16",
    },
    "wend": {
        "id": "wend",
        "name": "Wend",
        "tagline": "Tile every letter cell into orthogonal snaking words.",
        "url": "https://www.linkedin.com/games/wend",
        "sample_file": "wend/sample.txt",
        "input_hint": (
            "Paste letter rows ('#' or '.' for blocked cells) plus 'lengths: 5 5 5 6', "
            "or Wend JSON."
        ),
        "accent": "#b24020",
    },
    "sumbreak": {
        "id": "sumbreak",
        "name": "Sumbreak",
        "tagline": "Merge adjacent matching tiles & wildcards down to one tile.",
        "url": "https://www.linkedin.com/games/sumbreak",
        "sample_file": "sumbreak/sample.txt",
        "input_hint": (
            "Paste space-/comma-separated rows with numbers, operators (+2, x2, -1), "
            "and '.' for blanks, or Sumbreak JSON."
        ),
        "accent": "#0073b1",
    },
    "tango": {
        "id": "tango",
        "name": "Tango",
        "tagline": "Balance suns & moons with no 3 in a row and = / × edge clues.",
        "url": "https://www.linkedin.com/games/tango",
        "sample_file": "tango/sample.json",
        "input_hint": (
            "Paste an even N×N grid with S (sun), M (moon), '.' plus optional 'edges:' "
            "lines (1-indexed r1 c1 r2 c2 =|x), or Tango JSON."
        ),
        "accent": "#e07a16",
    },
    "pinpoint": {
        "id": "pinpoint",
        "name": "Pinpoint",
        "tagline": "Word association puzzle — guess the shared category.",
        "url": "https://www.linkedin.com/games/pinpoint",
        "sample_file": None,
        "input_hint": "Coming soon.",
        "accent": "#4f46e5",
        "coming_soon": True,
    },
    "crossclimb": {
        "id": "crossclimb",
        "name": "Crossclimb",
        "tagline": "Trivia word ladder — reorder and unlock the top & bottom words.",
        "url": "https://www.linkedin.com/games/crossclimb",
        "sample_file": None,
        "input_hint": "Coming soon.",
        "accent": "#0f766e",
        "coming_soon": True,
    },
}

GAME_ORDER = [
    "queens",
    "zip",
    "mini-sudoku",
    "patches",
    "wend",
    "sumbreak",
    "tango",
    "pinpoint",
    "crossclimb",
]
PLAYABLE_GAME_ORDER = [gid for gid in GAME_ORDER if not GAMES[gid].get("coming_soon")]

_SOLVER_CACHE: Dict[str, Any] = {}


def _load_solver(game_id: str) -> Any:
    """Dynamically load a game's solver module once (code only, never puzzle data)."""
    if game_id not in GAMES:
        raise KeyError(f"Unknown game: {game_id}")
    if game_id not in _SOLVER_CACHE:
        path = ROOT_DIR / game_id / "solver.py"
        mod_name = f"linkedin_solver_{game_id.replace('-', '_')}"
        spec = importlib.util.spec_from_file_location(mod_name, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not load solver for {game_id}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        _SOLVER_CACHE[game_id] = mod
    return _SOLVER_CACHE[game_id]


def _read_sample_text(game_id: str) -> str:
    return (ROOT_DIR / GAMES[game_id]["sample_file"]).read_text(encoding="utf-8")


def build_queens_steps(
    grid: List[List[str]], solution: List[Tuple[int, int]]
) -> List[Dict[str, Any]]:
    """Build a human-friendly logical placement order for a solved Queens grid."""
    n = len(grid)
    sol_by_row = {r: c for r, c in solution}
    avail = {(r, c) for r in range(n) for c in range(n)}
    rows_left = set(range(n))
    cols_left = set(range(n))
    all_regions = sorted({cell for row in grid for cell in row})
    regs_left = set(all_regions)
    reg_cells = {
        reg: [(r, c) for r in range(n) for c in range(n) if grid[r][c] == reg]
        for reg in all_regions
    }
    steps: List[Dict[str, Any]] = []

    def place_step(
        r: int, c: int, kind: str, scope: str, scope_label: str, reason: str
    ) -> None:
        reg = grid[r][c]
        elim = []
        for er, ec in list(avail):
            if (er, ec) == (r, c):
                continue
            if (
                er == r
                or ec == c
                or grid[er][ec] == reg
                or (abs(er - r) <= 1 and abs(ec - c) <= 1)
            ):
                elim.append([er, ec])
                avail.discard((er, ec))
        avail.discard((r, c))
        rows_left.discard(r)
        cols_left.discard(c)
        regs_left.discard(reg)
        steps.append(
            {
                "step": len(steps) + 1,
                "row": r,
                "col": c,
                "region": reg,
                "kind": kind,
                "scope": scope,
                "scope_label": scope_label,
                "reason": reason,
                "eliminated": elim,
            }
        )

    while rows_left:
        placed = False

        # 1. Forced single cell in a color region (most natural starting move in LinkedIn Queens)
        for reg in sorted(regs_left, key=lambda rg: sum(1 for cell in reg_cells[rg] if cell in avail)):
            cands = [cell for cell in reg_cells[reg] if cell in avail]
            if len(cands) == 1:
                r, c = cands[0]
                place_step(
                    r,
                    c,
                    "region_single",
                    "region",
                    reg,
                    f"Region {reg} has only 1 valid cell left — Row {r + 1}, Col {c + 1}.",
                )
                placed = True
                break
        if placed:
            continue

        # 2. Forced single cell in a row
        for r in sorted(rows_left):
            cands = [(r, c) for c in cols_left if (r, c) in avail]
            if len(cands) == 1:
                _, c = cands[0]
                place_step(
                    r,
                    c,
                    "row_single",
                    "row",
                    str(r),
                    f"Row {r + 1} has only 1 valid cell left — Col {c + 1}.",
                )
                placed = True
                break
        if placed:
            continue

        # 3. Forced single cell in a column
        for c in sorted(cols_left):
            cands = [(r, c) for r in rows_left if (r, c) in avail]
            if len(cands) == 1:
                r, _ = cands[0]
                place_step(
                    r,
                    c,
                    "col_single",
                    "col",
                    str(c),
                    f"Column {c + 1} has only 1 valid cell left — Row {r + 1}.",
                )
                placed = True
                break
        if placed:
            continue

        # 4. Elimination / branching fallback: choose the smallest remaining region/row
        best_reg = min(
            regs_left,
            key=lambda rg: sum(1 for cell in reg_cells[rg] if cell in avail),
        )
        cands = [cell for cell in reg_cells[best_reg] if cell in avail]
        sol_cell = next((cell for cell in cands if sol_by_row.get(cell[0]) == cell[1]), cands[0])
        r, c = sol_cell
        place_step(
            r,
            c,
            "deduction",
            "region",
            best_reg,
            f"Narrowing the {len(cands)} spots in region {best_reg} places a queen at Row {r + 1}, Col {c + 1}.",
        )

    return steps


def _solve_queens(text: str) -> Dict[str, Any]:
    mod = _load_solver("queens")
    grid = mod.parse_grid(text)
    t0 = time.perf_counter()
    sols = mod.solve(grid, max_solutions=2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if not sols:
        raise ValueError("No valid solution found for this Queens grid.")
    sol = sols[0]
    verified = mod.verify_solution(grid, sol)
    steps = build_queens_steps(grid, sol)
    return {
        "game": "queens",
        "size": len(grid),
        "grid": grid,
        "queens": [[r, c] for r, c in sol],
        "steps": steps,
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": (
            f"{len(grid)}×{len(grid)} board solved in {len(steps)} steps · Queens at "
            + ", ".join(f"({r + 1},{c + 1})" for r, c in sol)
        ),
    }


def _solve_zip(text: str) -> Dict[str, Any]:
    mod = _load_solver("zip")
    puzzle = mod.parse_puzzle(text)
    t0 = time.perf_counter()
    sols = mod.solve(puzzle, max_solutions=2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if not sols:
        raise ValueError("No valid Hamiltonian path found for this Zip puzzle.")
    path = sols[0]
    verified = mod.verify_solution(puzzle, path)
    walls = [[list(a), list(b)] for a, b in sorted(puzzle.walls)]
    numbers = {str(k): [v[0], v[1]] for k, v in sorted(puzzle.numbers.items())}
    return {
        "game": "zip",
        "rows": puzzle.rows,
        "cols": puzzle.cols,
        "numbers": numbers,
        "walls": walls,
        "path": [[r, c] for r, c in path],
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": (
            f"{puzzle.rows}×{puzzle.cols} path of {len(path)} cells across "
            f"{len(puzzle.numbers)} waypoints"
        ),
    }


def build_mini_sudoku_steps(
    puzzle: List[List[int]], solved: List[List[int]]
) -> List[Dict[str, Any]]:
    """Build a human-friendly step-by-step logical hint trace for a 6x6 Mini Sudoku."""
    board = [row[:] for row in puzzle]
    steps: List[Dict[str, Any]] = []

    def candidates(r: int, c: int) -> List[int]:
        if board[r][c] != 0:
            return []
        used = set(board[r]) | {board[rr][c] for rr in range(6)}
        br, bc = (r // 2) * 2, (c // 3) * 3
        for rr in range(br, br + 2):
            for cc in range(bc, bc + 3):
                used.add(board[rr][cc])
        return [d for d in range(1, 7) if d not in used]

    def record(r: int, c: int, val: int, kind: str, scope: str, scope_index: int, reason: str) -> None:
        board[r][c] = val
        steps.append(
            {
                "step": len(steps) + 1,
                "row": r,
                "col": c,
                "value": val,
                "kind": kind,
                "scope": scope,
                "scope_index": scope_index,
                "reason": reason,
            }
        )

    while True:
        empties = [(r, c) for r in range(6) for c in range(6) if board[r][c] == 0]
        if not empties:
            break

        # 1. Naked singles first (easiest for a human player to spot)
        placed = False
        for r, c in empties:
            cands = candidates(r, c)
            if len(cands) == 1:
                val = cands[0]
                record(
                    r,
                    c,
                    val,
                    "naked_single",
                    "cell",
                    r * 6 + c,
                    f"Only {val} fits in Row {r + 1}, Col {c + 1} — its row, column, and 2×3 box eliminate the other digits.",
                )
                placed = True
                break
        if placed:
            continue

        # 2. Hidden singles in rows, columns, and 2x3 boxes
        for r in range(6):
            for d in range(1, 7):
                if d in board[r]:
                    continue
                spots = [c for c in range(6) if d in candidates(r, c)]
                if len(spots) == 1:
                    c = spots[0]
                    record(
                        r,
                        c,
                        d,
                        "hidden_single",
                        "row",
                        r,
                        f"In Row {r + 1}, {d} can only go in Col {c + 1}.",
                    )
                    placed = True
                    break
            if placed:
                break
        if placed:
            continue

        for c in range(6):
            col_vals = {board[r][c] for r in range(6)}
            for d in range(1, 7):
                if d in col_vals:
                    continue
                spots = [r for r in range(6) if d in candidates(r, c)]
                if len(spots) == 1:
                    r = spots[0]
                    record(
                        r,
                        c,
                        d,
                        "hidden_single",
                        "col",
                        c,
                        f"In Col {c + 1}, {d} can only go in Row {r + 1}.",
                    )
                    placed = True
                    break
            if placed:
                break
        if placed:
            continue

        for box_idx in range(6):
            br, bc = (box_idx // 2) * 2, (box_idx % 2) * 3
            box_cells = [(r, c) for r in range(br, br + 2) for c in range(bc, bc + 3)]
            box_vals = {board[r][c] for r, c in box_cells}
            for d in range(1, 7):
                if d in box_vals:
                    continue
                spots = [(r, c) for r, c in box_cells if d in candidates(r, c)]
                if len(spots) == 1:
                    r, c = spots[0]
                    record(
                        r,
                        c,
                        d,
                        "hidden_single",
                        "box",
                        box_idx,
                        f"In Box {box_idx + 1} (rows {br + 1}–{br + 2}, cols {bc + 1}–{bc + 3}), {d} can only go at Row {r + 1}, Col {c + 1}.",
                    )
                    placed = True
                    break
            if placed:
                break
        if placed:
            continue

        # 3. Fallback (if puzzle requires guessing/lookahead): reveal MRV cell from solved board
        r, c = min(empties, key=lambda cell: len(candidates(cell[0], cell[1])))
        val = solved[r][c]
        record(
            r,
            c,
            val,
            "deduction",
            "cell",
            r * 6 + c,
            f"Eliminating deeper candidates places {val} at Row {r + 1}, Col {c + 1}.",
        )

    return steps


def _solve_mini_sudoku(text: str) -> Dict[str, Any]:
    mod = _load_solver("mini-sudoku")
    puzzle = mod.parse_grid(text)
    t0 = time.perf_counter()
    sols = mod.solve(puzzle, max_solutions=2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if not sols:
        raise ValueError("No valid solution found for this Mini Sudoku puzzle.")
    solved = sols[0]
    verified = mod.verify_solution(puzzle, solved)
    steps = build_mini_sudoku_steps(puzzle, solved)
    return {
        "game": "mini-sudoku",
        "puzzle": puzzle,
        "solution": solved,
        "steps": steps,
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": f"6×6 Mini Sudoku solved in {len(steps)} logical steps (2×3 boxes).",
    }


def _solve_patches(text: str) -> Dict[str, Any]:
    mod = _load_solver("patches")
    puzzle = mod.parse_puzzle(text)
    t0 = time.perf_counter()
    sols = mod.solve(puzzle, max_solutions=2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if not sols:
        raise ValueError("No valid rectangle partition found for this Patches puzzle.")
    sol = sols[0]
    verified = mod.verify_solution(puzzle, sol)
    clues = [
        {"index": i, "row": cl.row, "col": cl.col, "area": cl.area, "shape": cl.shape}
        for i, cl in enumerate(puzzle.clues)
    ]
    rects = [
        {
            "clue_index": rect.clue_index,
            "r0": rect.r0,
            "c0": rect.c0,
            "r1": rect.r1,
            "c1": rect.c1,
            "height": rect.r1 - rect.r0 + 1,
            "width": rect.c1 - rect.c0 + 1,
            "area": puzzle.clues[rect.clue_index].area,
            "shape": puzzle.clues[rect.clue_index].shape,
            "clue_row": puzzle.clues[rect.clue_index].row,
            "clue_col": puzzle.clues[rect.clue_index].col,
        }
        for rect in sorted(sol, key=lambda r: (r.r0, r.c0))
    ]
    return {
        "game": "patches",
        "rows": puzzle.rows,
        "cols": puzzle.cols,
        "clues": clues,
        "rects": rects,
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": f"{puzzle.rows}×{puzzle.cols} partitioned into {len(rects)} patches.",
    }


def _solve_wend(text: str, extra_words: Optional[List[str]] = None) -> Dict[str, Any]:
    mod = _load_solver("wend")
    grid, lengths = mod.parse_puzzle(text)
    dictionary = mod.load_dictionary(words=extra_words, lengths=lengths)
    t0 = time.perf_counter()
    sols = mod.solve(grid, lengths, dictionary, max_solutions=2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if not sols:
        raise ValueError("No valid word tiling found for this Wend puzzle.")
    sol = sols[0]
    verified = mod.verify_solution(grid, lengths, sol, dictionary)
    words = [
        {"word": word, "length": len(word), "path": [[r, c] for r, c in path]}
        for word, path in sol
    ]
    return {
        "game": "wend",
        "rows": len(grid),
        "cols": len(grid[0]),
        "grid": grid,
        "lengths": list(lengths),
        "dict_size": len(dictionary),
        "words": words,
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": "Tiled into " + ", ".join(item["word"] for item in words),
    }


def _cell_to_json(cell: Any) -> Dict[str, Any]:
    if cell is None:
        return {"kind": "empty", "label": ""}
    if isinstance(cell, int):
        return {"kind": "num", "value": cell, "label": str(cell)}
    op, operand = cell
    display_op = "×" if op == "*" else op
    return {"kind": "op", "op": op, "operand": operand, "label": f"{display_op}{operand}"}


def _solve_sumbreak(text: str) -> Dict[str, Any]:
    mod = _load_solver("sumbreak")
    grid = mod.parse_grid(text)
    t0 = time.perf_counter()
    best_val, seqs = mod.solve(grid, max_solutions=1)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if best_val is None or not seqs:
        raise ValueError("No valid sequence reduces this Sumbreak board to one tile.")
    moves = seqs[0]
    verified = mod.verify_solution(grid, moves, expected_value=best_val)

    # Build step-by-step board snapshots in memory for the interactive player
    board = [row[:] for row in grid]
    steps: List[Dict[str, Any]] = [
        {
            "step": 0,
            "move": None,
            "board": [[_cell_to_json(c) for c in row] for row in board],
        }
    ]
    for idx, ((sr, sc), (tr, tc)) in enumerate(moves, start=1):
        src_label = mod.format_cell(board[sr][sc])
        tgt_label = mod.format_cell(board[tr][tc])
        result = mod.apply_move(board[sr][sc], board[tr][tc])
        board[tr][tc] = result
        board[sr][sc] = None
        steps.append(
            {
                "step": idx,
                "move": {
                    "from": [sr, sc],
                    "to": [tr, tc],
                    "src_label": src_label,
                    "tgt_label": tgt_label,
                    "result": result,
                },
                "board": [[_cell_to_json(c) for c in row] for row in board],
            }
        )

    final_val, (final_r, final_c) = mod.replay_solution(grid, moves)
    return {
        "game": "sumbreak",
        "rows": len(grid),
        "cols": len(grid[0]),
        "final_value": final_val,
        "final_pos": [final_r, final_c],
        "move_count": len(moves),
        "steps": steps,
        "unique": None,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": (
            f"Final value {final_val} at ({final_r + 1}, {final_c + 1}) in {len(moves)} moves."
        ),
    }


def build_tango_steps(puzzle: Any, solved: List[List[str]]) -> List[Dict[str, Any]]:
    """Build a human-readable logical deduction trace for a Tango puzzle."""
    n = puzzle.size
    half = n // 2
    board = [list(row) for row in puzzle.grid]
    adj: Dict[Tuple[int, int], List[Tuple[Tuple[int, int], str]]] = {
        (r, c): [] for r in range(n) for c in range(n)
    }
    for a, b, kind in puzzle.edges:
        adj[a].append((b, kind))
        adj[b].append((a, kind))
    steps: List[Dict[str, Any]] = []
    name = {"S": "Sun", "M": "Moon"}
    opp = {"S": "M", "M": "S"}

    def rec(r: int, c: int, val: str, kind: str, scope: str, scope_idx: int, reason: str) -> None:
        board[r][c] = val
        steps.append(
            {
                "step": len(steps) + 1,
                "row": r,
                "col": c,
                "value": val,
                "kind": kind,
                "scope": scope,
                "scope_index": scope_idx,
                "reason": reason,
            }
        )

    while True:
        empties = [(r, c) for r in range(n) for c in range(n) if board[r][c] == "."]
        if not empties:
            break
        placed = False

        # 1. Edge '=' / 'x' constraint
        for r, c in empties:
            for (nr, nc), kind in adj[(r, c)]:
                nv = board[nr][nc]
                if nv != ".":
                    want = nv if kind == "=" else opp[nv]
                    sym_word = "same as" if kind == "=" else "opposite to"
                    rec(
                        r,
                        c,
                        want,
                        "edge",
                        "cell",
                        r * n + c,
                        f"Row {r + 1}, Col {c + 1} must be {sym_word} Row {nr + 1}, Col {nc + 1} ({name[nv]}) → {name[want]}.",
                    )
                    placed = True
                    break
            if placed:
                break
        if placed:
            continue

        # 2. No three-in-a-row (pairs & sandwiches)
        for r in range(n):
            for c0 in range(n - 2):
                line = (board[r][c0], board[r][c0 + 1], board[r][c0 + 2])
                for s in ("S", "M"):
                    if line == (s, s, "."):
                        rec(r, c0 + 2, opp[s], "no_three", "row", r, f"Avoid three {name[s]}s in Row {r + 1} → place {name[opp[s]]} at Col {c0 + 3}.")
                        placed = True
                        break
                    if line == (".", s, s):
                        rec(r, c0, opp[s], "no_three", "row", r, f"Avoid three {name[s]}s in Row {r + 1} → place {name[opp[s]]} at Col {c0 + 1}.")
                        placed = True
                        break
                    if line == (s, ".", s):
                        rec(r, c0 + 1, opp[s], "no_three", "row", r, f"Break the {name[s]}-{name[s]} gap in Row {r + 1} → place {name[opp[s]]} at Col {c0 + 2}.")
                        placed = True
                        break
                if placed:
                    break
            if placed:
                break
        if placed:
            continue

        for c in range(n):
            for r0 in range(n - 2):
                line = (board[r0][c], board[r0 + 1][c], board[r0 + 2][c])
                for s in ("S", "M"):
                    if line == (s, s, "."):
                        rec(r0 + 2, c, opp[s], "no_three", "col", c, f"Avoid three {name[s]}s in Col {c + 1} → place {name[opp[s]]} at Row {r0 + 3}.")
                        placed = True
                        break
                    if line == (".", s, s):
                        rec(r0, c, opp[s], "no_three", "col", c, f"Avoid three {name[s]}s in Col {c + 1} → place {name[opp[s]]} at Row {r0 + 1}.")
                        placed = True
                        break
                    if line == (s, ".", s):
                        rec(r0 + 1, c, opp[s], "no_three", "col", c, f"Break the {name[s]}-{name[s]} gap in Col {c + 1} → place {name[opp[s]]} at Row {r0 + 2}.")
                        placed = True
                        break
                if placed:
                    break
            if placed:
                break
        if placed:
            continue

        # 3. Row/column quota completion
        for r in range(n):
            for s in ("S", "M"):
                if board[r].count(s) == half:
                    for c in range(n):
                        if board[r][c] == ".":
                            rec(r, c, opp[s], "quota", "row", r, f"Row {r + 1} already has {half} {name[s]}s → fill Col {c + 1} with {name[opp[s]]}.")
                            placed = True
                            break
                if placed:
                    break
            if placed:
                break
        if placed:
            continue

        for c in range(n):
            col_vals = [board[r][c] for r in range(n)]
            for s in ("S", "M"):
                if col_vals.count(s) == half:
                    for r in range(n):
                        if board[r][c] == ".":
                            rec(r, c, opp[s], "quota", "col", c, f"Col {c + 1} already has {half} {name[s]}s → fill Row {r + 1} with {name[opp[s]]}.")
                            placed = True
                            break
                if placed:
                    break
            if placed:
                break
        if placed:
            continue

        # 4. Deeper deduction fallback
        r, c = empties[0]
        val = solved[r][c]
        rec(r, c, val, "deduction", "cell", r * n + c, f"Balance & edge constraints force {name[val]} at Row {r + 1}, Col {c + 1}.")

    return steps


def _solve_tango(text: str) -> Dict[str, Any]:
    mod = _load_solver("tango")
    puzzle = mod.parse_puzzle(text)
    t0 = time.perf_counter()
    sols = mod.solve(puzzle, max_solutions=2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    if not sols:
        raise ValueError("No valid solution found for this Tango puzzle.")
    solved = sols[0]
    verified = mod.verify_solution(puzzle, solved)
    steps = build_tango_steps(puzzle, solved)
    return {
        "game": "tango",
        "size": puzzle.size,
        "puzzle": [list(row) for row in puzzle.grid],
        "edges": [
            {"a": list(a), "b": list(b), "kind": kind} for a, b, kind in puzzle.edges
        ],
        "solution": solved,
        "steps": steps,
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": f"{puzzle.size}×{puzzle.size} Tango solved in {len(steps)} logical steps.",
    }


def solve_game(game_id: str, text: str, words: Optional[List[str]] = None) -> Dict[str, Any]:
    """Dispatch solving to the corresponding game module (in memory only)."""
    if game_id == "queens":
        return _solve_queens(text)
    if game_id == "zip":
        return _solve_zip(text)
    if game_id == "mini-sudoku":
        return _solve_mini_sudoku(text)
    if game_id == "patches":
        return _solve_patches(text)
    if game_id == "wend":
        return _solve_wend(text, extra_words=words)
    if game_id == "sumbreak":
        return _solve_sumbreak(text)
    if game_id == "tango":
        return _solve_tango(text)
    raise KeyError(f"Unknown game: {game_id}")


