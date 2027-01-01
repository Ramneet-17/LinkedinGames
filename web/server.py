#!/usr/bin/env python3
"""Stateless web server for the LinkedIn Games Solvers UI.

Design guarantees:
- Zero persistence: no database, no cookies, no temp files, no puzzle caching.
- Every response sets Cache-Control: no-store.
- Incognito / credential-free fetching: live fetch uses an anonymous, cookie-free
  GET to https://www.linkedin.com/games/<slug> with no Authorization/Cookie headers,
  no session tokens, no CAPTCHA bypass, and no undocumented API probing.
  When LinkedIn requires JavaScript rendering, login, or bot verification, the
  endpoint reports that honestly instead of substituting sample data.
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import mimetypes
import os
import re
import shutil
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = Path(__file__).resolve().parent
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))
import ocr as ocr_mod  # noqa: E402

MAX_BODY_BYTES = 512 * 1024
MAX_OCR_BODY_BYTES = 12 * 1024 * 1024
FETCH_TIMEOUT_SECONDS = 8.0
CHROME_TIMEOUT_SECONDS = 30.0
CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
    "chromium-browser",
)

LIVE_VIEW_URLS: Dict[str, str] = {
    "queens": "https://www.linkedin.com/games/view/queens/desktop/?skipStartScreen=true",
    "zip": "https://www.linkedin.com/games/view/zip/desktop/?skipStartScreen=true",
    "mini-sudoku": "https://www.linkedin.com/games/view/mini-sudoku/desktop/?skipStartScreen=true",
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
}

GAME_ORDER = ["queens", "zip", "mini-sudoku", "patches", "wend", "sumbreak"]

_STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}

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
    return {
        "game": "queens",
        "size": len(grid),
        "grid": grid,
        "queens": [[r, c] for r, c in sol],
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": (
            f"{len(grid)}×{len(grid)} board solved · Queens at "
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
    return {
        "game": "mini-sudoku",
        "puzzle": puzzle,
        "solution": solved,
        "unique": len(sols) == 1,
        "verified": verified,
        "elapsed_ms": elapsed_ms,
        "summary": "6×6 Mini Sudoku solved (2×3 boxes).",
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
    raise KeyError(f"Unknown game: {game_id}")


def classify_linkedin_html(html: str) -> Dict[str, Any]:
    """Inspect public LinkedIn HTML honestly without bypassing gates.

    Returns {"status": "requires_browser" | "blocked", "message": ...}.
    Note: LinkedIn's public game pages include harmless config keys such as
    "recaptchaV3Config", so we check page titles and challenge-specific markers
    rather than matching the bare substring "captcha".
    """
    lower = html.lower()
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    title = title_match.group(1).strip().lower() if title_match else ""

    if any(
        marker in title
        for marker in ("security verification", "captcha", "challenge")
    ) or any(
        marker in lower
        for marker in ("security verification", "arkose", "challenge/verify", "quick verification")
    ):
        return {
            "status": "blocked",
            "message": (
                "LinkedIn returned a verification/CAPTCHA page for automated HTTP requests. "
                "Open the game directly in your browser and paste the board to solve it."
            ),
        }
    if any(
        marker in lower
        for marker in (
            'action="/uas/login',
            "authwall",
            "join linkedin",
            "sign in to linkedin",
        )
    ):
        return {
            "status": "requires_browser",
            "message": (
                "LinkedIn redirected this automated HTTP request to a sign-in/auth wall. "
                "Open the game in your browser (guest mode works in a normal browser) and "
                "paste the board here to solve it in memory."
            ),
        }
    if "game-launch-page__iframe" in lower:
        return {
            "status": "requires_browser",
            "message": (
                "LinkedIn serves this game inside a JavaScript-driven iframe rather than "
                "static HTML, so plain incognito HTTP fetch cannot read today's board. "
                "Open it in your browser and paste the board here to solve it."
            ),
        }
    has_script = bool(re.search(r"<script[^>]+src=", lower)) or "__como_rehydration__" in lower
    if has_script:
        return {
            "status": "requires_browser",
            "message": (
                "LinkedIn serves today's board dynamically via client-side JavaScript rather "
                "than static HTML, so plain incognito HTTP fetch cannot read it. Paste the "
                "board here or connect a browser inspector to extract it directly."
            ),
        }
    return {
        "status": "requires_browser",
        "message": (
            "No parseable puzzle layout was found in the public HTML response. "
            "Open the game on LinkedIn and paste the board here to solve it."
        ),
    }


def _anonymous_open(req: urllib.request.Request, timeout: float = FETCH_TIMEOUT_SECONDS) -> Any:
    """Open a request with a fresh cookie-free opener (incognito, no session state)."""
    opener = urllib.request.build_opener()
    return opener.open(req, timeout=timeout)


def _find_chrome() -> Optional[str]:
    """Locate an installed Chrome/Chromium binary without installing anything."""
    for candidate in CHROME_CANDIDATES:
        if candidate.startswith("/"):
            if Path(candidate).is_file():
                return candidate
        else:
            found = shutil.which(candidate)
            if found:
                return found
    return None


def dump_incognito_dom(url: str, timeout: float = CHROME_TIMEOUT_SECONDS) -> str:
    """Render a public URL in a throwaway incognito headless Chrome profile.

    No user profile, cookies, saved credentials, or browser state are reused;
    the temporary user-data-dir is deleted immediately after exit.
    """
    chrome = _find_chrome()
    if not chrome:
        raise FileNotFoundError("Google Chrome / Chromium binary not found on this machine.")
    with tempfile.TemporaryDirectory(prefix="li_games_incog_") as tmpdir:
        proc = subprocess.run(
            [
                chrome,
                "--headless=new",
                "--incognito",
                f"--user-data-dir={tmpdir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-gpu",
                "--disable-extensions",
                "--disable-sync",
                "--virtual-time-budget=12000",
                "--dump-dom",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 and not proc.stdout:
            raise RuntimeError(f"Chrome exited with code {proc.returncode}.")
        return proc.stdout


def parse_queens_dom(dom: str) -> str:
    """Extract the N x N region color grid from LinkedIn Queens guest DOM."""
    cells: Dict[int, str] = {}
    for match in re.finditer(
        r'<div\s+[^>]*class="[^"]*\bqueens-cell-with-border\b[^"]*\bcell-color-(\d+)\b[^"]*"[^>]*'
        r'data-cell-idx="(\d+)"',
        dom,
    ):
        color_id, idx_str = match.group(1), match.group(2)
        cells[int(idx_str)] = color_id
    if not cells:
        for match in re.finditer(
            r'<div\s+[^>]*data-cell-idx="(\d+)"[^>]*class="[^"]*\bqueens-cell-with-border\b[^"]*'
            r'\bcell-color-(\d+)\b[^"]*"',
            dom,
        ):
            idx_str, color_id = match.group(1), match.group(2)
            cells[int(idx_str)] = color_id
    if not cells:
        raise ValueError("Could not find Queens board cells in rendered DOM.")

    size = int(round(len(cells) ** 0.5))
    if size * size != len(cells):
        raise ValueError(f"Expected a square Queens grid, found {len(cells)} cells.")

    rows = []
    for r in range(size):
        row_tokens = []
        for c in range(size):
            idx = r * size + c
            if idx not in cells:
                raise ValueError(f"Missing Queens cell index {idx}.")
            row_tokens.append(f"R{cells[idx]}")
        rows.append(" ".join(row_tokens))
    return "\n".join(rows)


class _ZipDOMParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: Optional[int] = None
        self.cols: Optional[int] = None
        self._div_depth = 0
        self._cur_idx: Optional[int] = None
        self._cur_depth: Optional[int] = None
        self._in_content = False
        self._content_depth: Optional[int] = None
        self._buf: List[str] = []
        self.numbers: Dict[int, int] = {}
        self.wall_dirs: Dict[int, set] = {}

    def _record_wall_tokens(self, cls: str) -> None:
        if self._cur_idx is None:
            return
        dirs = self.wall_dirs.setdefault(self._cur_idx, set())
        for token in cls.split():
            if "wall" not in token:
                continue
            for side in ("top", "bottom", "left", "right"):
                if re.search(rf"(?:^|[-_]){side}(?:$|[-_])", token):
                    dirs.add(side)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag != "div":
            return
        self._div_depth += 1
        d = {k: (v or "") for k, v in attrs}
        cls = d.get("class", "")
        cls_tokens = cls.split()
        style = d.get("style", "")

        if "trail-grid" in cls_tokens and "--rows:" in style:
            m = re.search(r"--rows:\s*(\d+);\s*--cols:\s*(\d+)", style)
            if m:
                self.rows, self.cols = int(m.group(1)), int(m.group(2))

        if "data-cell-idx" in d and "trail-cell" in cls_tokens:
            self._cur_idx = int(d["data-cell-idx"])
            self._cur_depth = self._div_depth
            self._record_wall_tokens(cls)
        elif self._cur_idx is not None:
            self._record_wall_tokens(cls)
            if "trail-cell-content" in cls_tokens:
                self._in_content = True
                self._content_depth = self._div_depth
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_content:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "div":
            return
        if self._in_content and self._div_depth == self._content_depth:
            txt = "".join(self._buf).strip()
            if txt.isdigit() and self._cur_idx is not None:
                self.numbers[int(txt)] = self._cur_idx
            self._in_content = False
        if self._cur_idx is not None and self._div_depth == self._cur_depth:
            self._cur_idx = None
        self._div_depth -= 1


def parse_zip_dom(dom: str) -> str:
    """Extract Zip grid dimensions, waypoints, and any walls from guest DOM."""
    parser = _ZipDOMParser()
    parser.feed(dom)
    if not parser.rows or not parser.cols or not parser.numbers:
        raise ValueError("Could not find Zip board data in rendered DOM.")

    rows, cols = parser.rows, parser.cols
    numbers = {
        str(num): [idx // cols, idx % cols]
        for num, idx in sorted(parser.numbers.items())
    }
    wall_set = set()
    for idx, dirs in parser.wall_dirs.items():
        r, c = divmod(idx, cols)
        for side in dirs:
            if side == "top" and r > 0:
                a, b = (r - 1, c), (r, c)
            elif side == "bottom" and r + 1 < rows:
                a, b = (r, c), (r + 1, c)
            elif side == "left" and c > 0:
                a, b = (r, c - 1), (r, c)
            elif side == "right" and c + 1 < cols:
                a, b = (r, c), (r, c + 1)
            else:
                continue
            wall_set.add((a, b))

    walls = [[list(a), list(b)] for a, b in sorted(wall_set)]
    return json.dumps({"rows": rows, "cols": cols, "numbers": numbers, "walls": walls})


class _MiniSudokuDOMParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._div_depth = 0
        self._cur_idx: Optional[int] = None
        self._cur_depth: Optional[int] = None
        self._in_content = False
        self._content_depth: Optional[int] = None
        self._buf: List[str] = []
        self.cells: Dict[int, int] = {}

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag != "div":
            return
        self._div_depth += 1
        d = {k: (v or "") for k, v in attrs}
        cls_tokens = d.get("class", "").split()
        if "data-cell-idx" in d and "sudoku-cell" in cls_tokens:
            self._cur_idx = int(d["data-cell-idx"])
            self._cur_depth = self._div_depth
        elif self._cur_idx is not None and "sudoku-cell-content" in cls_tokens:
            self._in_content = True
            self._content_depth = self._div_depth
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_content:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "div":
            return
        if self._in_content and self._div_depth == self._content_depth:
            txt = "".join(self._buf).strip()
            if self._cur_idx is not None:
                self.cells[self._cur_idx] = int(txt) if txt.isdigit() else 0
            self._in_content = False
        if self._cur_idx is not None and self._div_depth == self._cur_depth:
            self._cur_idx = None
        self._div_depth -= 1


def parse_mini_sudoku_dom(dom: str) -> str:
    """Extract the 6x6 clue grid from LinkedIn Mini Sudoku guest DOM."""
    parser = _MiniSudokuDOMParser()
    parser.feed(dom)
    if len(parser.cells) != 36:
        raise ValueError(
            f"Expected 36 Mini Sudoku cells in rendered DOM, found {len(parser.cells)}."
        )
    lines = []
    for r in range(6):
        row = [str(parser.cells[r * 6 + c]) if parser.cells[r * 6 + c] else "." for c in range(6)]
        lines.append(" ".join(row))
    return "\n".join(lines)


_DOM_PARSERS: Dict[str, Callable[[str], str]] = {
    "queens": parse_queens_dom,
    "zip": parse_zip_dom,
    "mini-sudoku": parse_mini_sudoku_dom,
}


def _ws_send(sock: socket.socket, obj: Dict[str, Any]) -> None:
    payload = json.dumps(obj).encode("utf-8")
    mask = os.urandom(4)
    header = bytearray([0x81])
    n = len(payload)
    if n < 126:
        header.append(0x80 | n)
    elif n < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", n))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", n))
    header.extend(mask)
    sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))


def _ws_recv_exact(sock: socket.socket, count: int) -> bytes:
    buf = bytearray()
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            raise EOFError("DevTools WebSocket closed unexpectedly.")
        buf.extend(chunk)
    return bytes(buf)


def _ws_recv_json(sock: socket.socket) -> Dict[str, Any]:
    while True:
        b1, b2 = _ws_recv_exact(sock, 2)
        opcode = b1 & 0x0F
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", _ws_recv_exact(sock, 2))[0]
        elif length == 127:
            length = struct.unpack("!Q", _ws_recv_exact(sock, 8))[0]
        if b2 & 0x80:
            mask = _ws_recv_exact(sock, 4)
            raw = bytes(b ^ mask[i % 4] for i, b in enumerate(_ws_recv_exact(sock, length)))
        else:
            raw = _ws_recv_exact(sock, length)
        if opcode == 0x01:
            return json.loads(raw.decode("utf-8"))
        if opcode == 0x08:
            raise EOFError("DevTools WebSocket closed.")


def _cdp_eval(sock: socket.socket, msg_id: int, expression: str) -> Any:
    _ws_send(
        sock,
        {
            "id": msg_id,
            "method": "Runtime.evaluate",
            "params": {"expression": expression, "returnByValue": True},
        },
    )
    while True:
        msg = _ws_recv_json(sock)
        if msg.get("id") == msg_id:
            return msg.get("result", {}).get("result", {}).get("value")


_SDUI_EXTRACT_JS: Dict[str, str] = {
    "patches": """(() => {
  const g = document.querySelector("[data-testid=interactive-grid]");
  if (!g) return null;
  const cells = [...g.querySelectorAll("[data-testid^=cell-]")].filter(
    e => /^cell-\\d+$/.test(e.dataset.testid)
  );
  if (!cells.length) return null;
  const style = g.getAttribute("style") || "";
  const clues = cells
    .filter(c => c.querySelector("[data-shape]"))
    .map(c => ({
      idx: Number(c.dataset.testid.split("-")[1]),
      shape: c.querySelector("[data-shape]").getAttribute("data-shape") || "",
      text: (c.innerText || "").trim(),
      aria: c.getAttribute("aria-label") || ""
    }));
  return { total: cells.length, style, clues };
})()""",
    "wend": """(() => {
  const g = document.querySelector("[data-testid=interactive-grid]");
  if (!g) return null;
  const cells = [...g.querySelectorAll("[data-testid^=cell-]")].filter(
    e => /^cell-\\d+$/.test(e.dataset.testid)
  );
  if (!cells.length) return null;
  const style = g.getAttribute("style") || "";
  const items = cells.map(c => ({
    idx: Number(c.dataset.testid.split("-")[1]),
    text: (c.innerText || "").trim()
  }));
  const rowEls = [...document.querySelectorAll("[data-testid^=wend-word-list-slots-]")];
  const lengths = rowEls.map(r =>
    r.querySelectorAll("[data-testid^=wend-word-list-slot-]").length
  ).filter(n => n > 0);
  return { total: cells.length, style, items, lengths };
})()""",
    "sumbreak": """(() => {
  const els = [...document.querySelectorAll("text")].filter(e => {
    const t = (e.textContent || "").trim();
    if (!/^(?:\\d+|[+×xX\\-*]\\d+)$/.test(t)) return false;
    const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.y > 80;
  });
  if (!els.length) return null;
  return {
    items: els.map(e => {
      const r = e.getBoundingClientRect();
      return {
        text: (e.textContent || "").trim(),
        x: r.x + r.width / 2,
        y: r.y + r.height / 2
      };
    })
  };
})()""",
}

_PATCHES_SHAPE_MAP: Dict[str, str] = {
    "PatchesShapeConstraint_SQUARE": "S",
    "PatchesShapeConstraint_HORIZONTAL_RECT": "W",
    "PatchesShapeConstraint_VERTICAL_RECT": "T",
    "PatchesShapeConstraint_UNKNOWN": "A",
}


def sdui_patches_to_text(data: Dict[str, Any]) -> str:
    """Convert extracted Patches DOM payload into solver grid text."""
    total = int(data.get("total", 0))
    clues = data.get("clues", [])
    if total <= 0 or not clues:
        raise ValueError("No Patches board clues found in live DOM.")

    size_m = re.findall(r":\s*(\d+)", str(data.get("style", "")))
    if len(size_m) >= 2 and int(size_m[0]) * int(size_m[1]) == total:
        rows, cols = int(size_m[0]), int(size_m[1])
    else:
        side = int(round(total ** 0.5))
        if side * side != total:
            raise ValueError(f"Could not determine Patches grid size for {total} cells.")
        rows = cols = side

    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for clue in clues:
        idx = int(clue["idx"])
        r, c = divmod(idx, cols)
        shape_code = _PATCHES_SHAPE_MAP.get(str(clue.get("shape", "")), "")
        if not shape_code:
            aria = str(clue.get("aria", "")).lower()
            if "square" in aria:
                shape_code = "S"
            elif "wide" in aria:
                shape_code = "W"
            elif "tall" in aria:
                shape_code = "T"
            else:
                shape_code = "A"
        raw_text = str(clue.get("text", "")).strip()
        area_str = raw_text if raw_text.isdigit() else "?"
        grid[r][c] = f"{area_str}{shape_code}"
    return "\n".join(" ".join(row) for row in grid)


def sdui_wend_to_text(data: Dict[str, Any]) -> str:
    """Convert extracted Wend DOM payload into solver text with target lengths."""
    total = int(data.get("total", 0))
    items = data.get("items", [])
    lengths = [int(n) for n in data.get("lengths", []) if int(n) > 0]
    if total <= 0 or not items or not lengths:
        raise ValueError("Incomplete Wend board or word lengths found in live DOM.")

    size_m = re.findall(r":\s*(\d+)", str(data.get("style", "")))
    if len(size_m) >= 2 and int(size_m[0]) * int(size_m[1]) == total:
        rows, cols = int(size_m[0]), int(size_m[1])
    else:
        side = int(round(total ** 0.5))
        if side * side != total:
            raise ValueError(f"Could not determine Wend grid size for {total} cells.")
        rows = cols = side

    grid = [["#" for _ in range(cols)] for _ in range(rows)]
    for item in items:
        idx = int(item["idx"])
        txt = str(item.get("text", "")).strip().upper()
        r, c = divmod(idx, cols)
        if 0 <= r < rows and 0 <= c < cols and txt and txt.isalpha():
            grid[r][c] = txt[0]

    lines = [" ".join(row) for row in grid]
    lines.append("")
    lines.append("lengths: " + " ".join(str(n) for n in lengths))
    return "\n".join(lines)


def _cluster_1d(vals: List[float], tol: float = 20.0) -> List[float]:
    if not vals:
        return []
    ordered = sorted(vals)
    groups: List[List[float]] = [[ordered[0]]]
    for v in ordered[1:]:
        if v - statistics.mean(groups[-1]) <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [statistics.mean(g) for g in groups]


def sdui_sumbreak_to_text(data: Dict[str, Any]) -> str:
    """Convert extracted Sumbreak SVG tile payload into solver grid text."""
    items = data.get("items", [])
    if not items:
        raise ValueError("No Sumbreak tiles found in live DOM.")

    xs = [float(it["x"]) for it in items]
    ys = [float(it["y"]) for it in items]
    row_centers = _cluster_1d(ys, tol=25.0)
    col_centers = _cluster_1d(xs, tol=25.0)

    grid = [["." for _ in range(len(col_centers))] for _ in range(len(row_centers))]
    for it in items:
        x, y = float(it["x"]), float(it["y"])
        r = min(range(len(row_centers)), key=lambda i: abs(row_centers[i] - y))
        c = min(range(len(col_centers)), key=lambda i: abs(col_centers[i] - x))
        tok = str(it["text"]).strip().replace("×", "x").replace("X", "x").replace("−", "-")
        grid[r][c] = tok
    return "\n".join(" ".join(row) for row in grid)


_SDUI_CONVERTERS: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "patches": sdui_patches_to_text,
    "wend": sdui_wend_to_text,
    "sumbreak": sdui_sumbreak_to_text,
}


def fetch_sdui_game_data(game_id: str, timeout: float = CHROME_TIMEOUT_SECONDS) -> Dict[str, Any]:
    """Open a game's public guest page in throwaway incognito Chrome, click Start game,
    and read only the rendered puzzle board DOM."""
    chrome = _find_chrome()
    if not chrome:
        raise FileNotFoundError("Google Chrome / Chromium binary not found on this machine.")

    url = GAMES[game_id]["url"].rstrip("/") + "/"
    extract_js = _SDUI_EXTRACT_JS[game_id]

    with tempfile.TemporaryDirectory(prefix="li_games_sdui_") as tmpdir:
        proc = subprocess.Popen(
            [
                chrome,
                "--headless=new",
                "--incognito",
                f"--user-data-dir={tmpdir}",
                "--remote-debugging-port=0",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-gpu",
                "--disable-extensions",
                "--disable-sync",
                "--window-size=1280,900",
                url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        sock: Optional[socket.socket] = None
        try:
            port_file = Path(tmpdir) / "DevToolsActivePort"
            deadline = time.monotonic() + min(timeout, 10.0)
            while time.monotonic() < deadline and not port_file.exists():
                time.sleep(0.1)
            if not port_file.exists():
                raise RuntimeError("Incognito Chrome did not expose DevToolsActivePort.")

            port = int(port_file.read_text(encoding="utf-8").splitlines()[0])
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
            page = next((t for t in targets if t.get("type") == "page"), None)
            if not page:
                raise RuntimeError("No browser page target found.")

            ws_path = "/" + page["webSocketDebuggerUrl"].split("/", 3)[3]
            sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
            ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
            handshake = (
                f"GET {ws_path} HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {ws_key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            )
            sock.sendall(handshake.encode("ascii"))
            buf = b""
            while b"\r\n\r\n" not in buf:
                buf += sock.recv(4096)

            msg_id = 1
            # Let LinkedIn's guest start screen finish initializing before clicking Start game.
            time.sleep(4.0)
            clicked = False
            for _ in range(15):
                clicked = bool(
                    _cdp_eval(
                        sock,
                        msg_id,
                        '(() => { const a = [...document.querySelectorAll("a")]'
                        '.find(x => /start game/i.test(x.textContent || "")); '
                        'if (a) { a.click(); return true; } return false; })()',
                    )
                )
                msg_id += 1
                if clicked:
                    break
                time.sleep(0.3)

            if not clicked:
                raise RuntimeError("Could not find the public 'Start game' button.")

            payload = None
            for _ in range(25):
                time.sleep(0.4)
                payload = _cdp_eval(sock, msg_id, extract_js)
                msg_id += 1
                if payload:
                    break

            if not payload:
                cur_url = _cdp_eval(sock, msg_id, "location.href") or url
                raise ValueError(
                    f"Board did not render after clicking Start game (landed on {cur_url})."
                )
            return payload
        finally:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


def fetch_linkedin_puzzle(
    game_id: str,
    dom_fetcher: Callable[[str], str] = dump_incognito_dom,
    sdui_fetcher: Callable[[str], Dict[str, Any]] = fetch_sdui_game_data,
    opener: Callable[..., Any] = _anonymous_open,
) -> Dict[str, Any]:
    """Fetch and solve a public LinkedIn game anonymously (incognito, zero credentials)."""
    info = GAMES[game_id]

    if game_id in LIVE_VIEW_URLS and game_id in _DOM_PARSERS:
        target_url = LIVE_VIEW_URLS[game_id]
        try:
            dom = dom_fetcher(target_url)
        except FileNotFoundError as exc:
            return {
                "ok": False,
                "status": "requires_browser",
                "game": game_id,
                "url": info["url"],
                "message": f"{exc} Paste today's board manually to solve it.",
            }
        except (subprocess.TimeoutExpired, OSError, RuntimeError) as exc:
            return {
                "ok": False,
                "status": "network_error",
                "game": game_id,
                "url": info["url"],
                "message": (
                    f"Could not render {target_url} in incognito Chrome ({exc}). "
                    "Paste today's board directly or try the sample puzzle."
                ),
            }

        try:
            puzzle_text = _DOM_PARSERS[game_id](dom)
            result = solve_game(game_id, puzzle_text)
        except ValueError as exc:
            verdict = classify_linkedin_html(dom)
            return {
                "ok": False,
                "status": verdict["status"],
                "game": game_id,
                "url": info["url"],
                "message": f"{exc} ({verdict['message']})",
            }

        return {
            "ok": True,
            "source": "linkedin_live",
            "game": game_id,
            "url": target_url,
            "puzzle_text": puzzle_text,
            "result": result,
        }

    if game_id in _SDUI_CONVERTERS:
        try:
            raw_data = sdui_fetcher(game_id)
        except FileNotFoundError as exc:
            return {
                "ok": False,
                "status": "requires_browser",
                "game": game_id,
                "url": info["url"],
                "message": f"{exc} Use Screenshot OCR or Paste Board instead.",
            }
        except (subprocess.TimeoutExpired, OSError, RuntimeError, EOFError) as exc:
            return {
                "ok": False,
                "status": "network_error",
                "game": game_id,
                "url": info["url"],
                "message": (
                    f"Could not load {info['name']} in incognito Chrome ({exc}). "
                    "Try again or use Screenshot OCR / Sample."
                ),
            }
        except ValueError as exc:
            return {
                "ok": False,
                "status": "requires_browser",
                "game": game_id,
                "url": info["url"],
                "message": f"{exc} Try again or use Screenshot OCR / Sample.",
            }

        try:
            puzzle_text = _SDUI_CONVERTERS[game_id](raw_data)
            result = solve_game(game_id, puzzle_text)
        except ValueError as exc:
            return {
                "ok": False,
                "status": "requires_browser",
                "game": game_id,
                "url": info["url"],
                "message": f"Fetched board could not be solved: {exc}",
            }

        return {
            "ok": True,
            "source": "linkedin_live",
            "game": game_id,
            "url": info["url"],
            "puzzle_text": puzzle_text,
            "result": result,
        }

    # Generic fallback for any future game slug
    req = urllib.request.Request(
        info["url"],
        headers={
            "User-Agent": (
                "Mozilla/5.0 (compatible; LinkedinGamesSolver/1.0; +local-stateless)"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
        },
        method="GET",
    )
    try:
        with opener(req, timeout=FETCH_TIMEOUT_SECONDS) as resp:
            status_code = getattr(resp, "status", 200)
            body = resp.read(512 * 1024).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 429, 999):
            return {
                "ok": False,
                "status": "blocked",
                "game": game_id,
                "url": info["url"],
                "message": (
                    f"LinkedIn declined the automated HTTP request (HTTP {exc.code}). "
                    "Open the game directly in your browser and paste the board here to solve it."
                ),
            }
        return {
            "ok": False,
            "status": "network_error",
            "game": game_id,
            "url": info["url"],
            "message": f"HTTP {exc.code} while fetching {info['url']}.",
        }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {
            "ok": False,
            "status": "network_error",
            "game": game_id,
            "url": info["url"],
            "message": (
                f"Could not reach {info['url']} ({exc}). "
                "Paste today's board directly or try the sample puzzle."
            ),
        }

    if status_code >= 400:
        return {
            "ok": False,
            "status": "blocked",
            "game": game_id,
            "url": info["url"],
            "message": f"LinkedIn returned HTTP {status_code}. Paste the board manually to solve it.",
        }

    verdict = classify_linkedin_html(body)
    return {
        "ok": False,
        "status": verdict["status"],
        "game": game_id,
        "url": info["url"],
        "message": verdict["message"],
    }


def make_handler(
    fetcher: Callable[[str], Dict[str, Any]] = fetch_linkedin_puzzle,
    ocr_handler: Callable[[str, str], Dict[str, Any]] = ocr_mod.ocr_screenshot,
) -> type:
    """Create an HTTP request handler class bound to `fetcher` and `ocr_handler`."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Keep server quiet and do not persist request payloads anywhere.
            pass

        def _send_headers_common(self) -> None:
            self.send_header(
                "Cache-Control", "no-store, no-cache, must-revalidate, max-age=0"
            )
            self.send_header("Pragma", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")

        def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self._send_headers_common()
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self, max_bytes: int = MAX_BODY_BYTES) -> Dict[str, Any]:
            length_str = self.headers.get("Content-Length", "0")
            try:
                length = int(length_str)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length header.") from exc
            if length < 0 or length > max_bytes:
                raise ValueError("Request body is too large.")
            if length == 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object.")
            return data

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path in _STATIC_FILES:
                filename, content_type = _STATIC_FILES[path]
                file_path = (WEB_DIR / filename).resolve()
                if file_path.parent != WEB_DIR.resolve() or not file_path.is_file():
                    self._send_json({"ok": False, "error": "Not found"}, status=404)
                    return
                raw = file_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(raw)))
                self._send_headers_common()
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/games":
                games_list = [
                    {
                        "id": GAMES[gid]["id"],
                        "name": GAMES[gid]["name"],
                        "tagline": GAMES[gid]["tagline"],
                        "url": GAMES[gid]["url"],
                        "input_hint": GAMES[gid]["input_hint"],
                        "accent": GAMES[gid]["accent"],
                    }
                    for gid in GAME_ORDER
                ]
                self._send_json(
                    {"ok": True, "storage": "none", "games": games_list}
                )
                return

            if path.startswith("/api/sample/"):
                game_id = path[len("/api/sample/") :]
                if game_id not in GAMES:
                    self._send_json({"ok": False, "error": "Unknown game."}, status=404)
                    return
                sample_text = _read_sample_text(game_id)
                self._send_json({"ok": True, "game": game_id, "input": sample_text})
                return

            self._send_json({"ok": False, "error": "Not found"}, status=404)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path.startswith("/api/solve/"):
                game_id = path[len("/api/solve/") :]
                if game_id not in GAMES:
                    self._send_json({"ok": False, "error": "Unknown game."}, status=404)
                    return
                try:
                    body = self._read_json_body()
                    use_sample = bool(body.get("sample"))
                    if use_sample:
                        text = _read_sample_text(game_id)
                        source = "sample"
                    else:
                        text = body.get("input", "")
                        source = "custom"
                    if not isinstance(text, str) or not text.strip():
                        raise ValueError("Please provide a puzzle input.")
                    words = body.get("words")
                    if words is not None and (
                        not isinstance(words, list)
                        or not all(isinstance(w, str) for w in words)
                    ):
                        raise ValueError("`words` must be a list of strings.")
                    result = solve_game(game_id, text, words=words)
                    self._send_json(
                        {"ok": True, "source": source, "result": result}
                    )
                except (ValueError, json.JSONDecodeError) as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=400)
                return

            if path.startswith("/api/fetch-and-solve/"):
                game_id = path[len("/api/fetch-and-solve/") :]
                if game_id not in GAMES:
                    self._send_json({"ok": False, "error": "Unknown game."}, status=404)
                    return
                outcome = fetcher(game_id)
                self._send_json(outcome, status=200)
                return

            if path.startswith("/api/ocr/"):
                game_id = path[len("/api/ocr/") :]
                if game_id not in GAMES:
                    self._send_json({"ok": False, "error": "Unknown game."}, status=404)
                    return
                try:
                    body = self._read_json_body(max_bytes=MAX_OCR_BODY_BYTES)
                    image_payload = body.get("image", "")
                    ocr_out = ocr_handler(game_id, image_payload)
                    extracted_text = ocr_out["extracted_text"]
                    result = None
                    auto_solved = False
                    solve_error = None
                    try:
                        result = solve_game(game_id, extracted_text)
                        auto_solved = True
                    except ValueError as exc:
                        solve_error = str(exc)
                    self._send_json(
                        {
                            "ok": True,
                            "source": "screenshot",
                            "extracted_text": extracted_text,
                            "token_count": ocr_out.get("token_count", 0),
                            "hint": ocr_out.get("hint", ""),
                            "auto_solved": auto_solved,
                            "result": result,
                            "solve_error": solve_error,
                        },
                        status=200,
                    )
                except (ValueError, json.JSONDecodeError) as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=400)
                except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=500)
                return

            self._send_json({"ok": False, "error": "Not found"}, status=404)

    return Handler


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the stateless LinkedIn Games Solvers web UI."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args(argv)

    mimetypes.init()
    server = ThreadingHTTPServer((args.host, args.port), make_handler())
    print(f"LinkedIn Games Solver UI running at http://{args.host}:{args.port}")
    print("Mode: stateless (zero storage, Cache-Control: no-store)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
