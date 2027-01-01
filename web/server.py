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
import importlib.util
import json
import mimetypes
import re
import sys
import time
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = Path(__file__).resolve().parent
MAX_BODY_BYTES = 512 * 1024
FETCH_TIMEOUT_SECONDS = 8.0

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


def fetch_linkedin_puzzle(
    game_id: str,
    opener: Callable[..., Any] = _anonymous_open,
) -> Dict[str, Any]:
    """Attempt an anonymous, cookie-free GET to the public LinkedIn game URL."""
    info = GAMES[game_id]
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
) -> type:
    """Create an HTTP request handler class bound to `fetcher`."""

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

        def _read_json_body(self) -> Dict[str, Any]:
            length_str = self.headers.get("Content-Length", "0")
            try:
                length = int(length_str)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length header.") from exc
            if length < 0 or length > MAX_BODY_BYTES:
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
