#!/usr/bin/env python3
"""FastAPI server for Puzzle Desk (LinkedIn Games Solvers).

Layout:
- web/server.py         FastAPI app, middleware, RAM-only cache, and HTTP routes (this file)
- web/solver_bridge.py  In-memory bridge to the standalone solver modules
- web/fetchers.py       Incognito Chrome DOM/CDP fetchers and board parsers
- web/ocr.py            Local macOS Vision OCR + Pillow preprocessing
- web/static/           Frontend HTML, CSS, shared helpers, and per-game ES module renderers
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))

import ocr as ocr_mod  # noqa: E402
import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fetchers import (  # noqa: E402, F401
    classify_linkedin_html,
    dump_incognito_dom,
    fetch_linkedin_puzzle,
    fetch_sdui_game_data,
    parse_mini_sudoku_dom,
    parse_queens_dom,
    parse_tango_dom,
    parse_zip_dom,
    sdui_patches_to_text,
    sdui_sumbreak_to_text,
    sdui_wend_to_text,
)
from pydantic import BaseModel  # noqa: E402
from solver_bridge import (  # noqa: E402, F401
    GAME_ORDER,
    GAMES,
    PLAYABLE_GAME_ORDER,
    _read_sample_text,
    solve_game,
)
from starlette.concurrency import run_in_threadpool  # noqa: E402

MAX_BODY_BYTES = 512 * 1024
MAX_OCR_BODY_BYTES = 12 * 1024 * 1024


class SolveRequest(BaseModel):
    input: str = ""
    sample: bool = False
    words: Optional[List[str]] = None


class OcrRequest(BaseModel):
    image: str = ""


def create_app(
    fetcher: Callable[[str], Dict[str, Any]] = fetch_linkedin_puzzle,
    ocr_handler: Callable[[str, str], Dict[str, Any]] = ocr_mod.ocr_screenshot,
) -> FastAPI:
    """Create the stateless FastAPI application bound to `fetcher` and `ocr_handler`."""
    fastapi_app = FastAPI(
        title="Puzzle Desk API",
        description=(
            "Stateless on disk, RAM-only session API for solving Queens, Zip, Mini Sudoku, "
            "Patches, Wend, Sumbreak, and Tango using incognito guest fetches or local OCR."
        ),
        version="2.2.0",
    )

    # Strictly in-process RAM cache (never written to disk; wiped on server restart or flush).
    cache_lock = threading.Lock()
    ram_cache: Dict[str, Dict[str, Any]] = {}

    def _cache_bytes_locked() -> int:
        if not ram_cache:
            return 0
        import json as _json

        return len(_json.dumps(ram_cache, separators=(",", ":")).encode("utf-8"))

    @fastapi_app.middleware("http")
    async def no_store_headers(request: Request, call_next: Callable[..., Any]) -> Any:
        response = await call_next(request)
        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def _serve_asset(rel_path: str, media_type: str) -> Any:
        static_root = STATIC_DIR.resolve()
        file_path = (static_root / rel_path).resolve()
        if static_root not in file_path.parents or not file_path.is_file():
            return JSONResponse({"ok": False, "error": "Not found"}, status_code=404)
        return FileResponse(file_path, media_type=media_type)

    @fastapi_app.get("/", include_in_schema=False)
    @fastapi_app.get("/index.html", include_in_schema=False)
    async def index_page() -> Any:
        return _serve_asset("index.html", "text/html; charset=utf-8")

    @fastapi_app.get("/styles.css", include_in_schema=False)
    async def styles_asset() -> Any:
        return _serve_asset("styles.css", "text/css; charset=utf-8")

    @fastapi_app.get("/favicon.svg", include_in_schema=False)
    async def favicon_asset() -> Any:
        return _serve_asset("favicon.svg", "image/svg+xml")

    @fastapi_app.get("/app.js", include_in_schema=False)
    async def script_asset() -> Any:
        return _serve_asset("app.js", "application/javascript; charset=utf-8")

    @fastapi_app.get("/shared.js", include_in_schema=False)
    async def shared_asset() -> Any:
        return _serve_asset("shared.js", "application/javascript; charset=utf-8")

    @fastapi_app.get("/calendar.js", include_in_schema=False)
    async def calendar_asset() -> Any:
        return _serve_asset("calendar.js", "application/javascript; charset=utf-8")

    @fastapi_app.get("/renderers/{module_name}.js", include_in_schema=False)
    async def renderer_asset(module_name: str) -> Any:
        return _serve_asset(
            f"renderers/{module_name}.js", "application/javascript; charset=utf-8"
        )

    @fastapi_app.get("/api/health")
    async def health_check() -> Dict[str, Any]:
        with cache_lock:
            cached_count = len(ram_cache)
            used_bytes = _cache_bytes_locked()
        return {
            "ok": True,
            "storage": "ram_only",
            "cached_games": cached_count,
            "cache_bytes": used_bytes,
            "games": len(PLAYABLE_GAME_ORDER),
            "total_games": len(GAME_ORDER),
        }

    @fastapi_app.get("/api/cache")
    async def get_cache() -> Dict[str, Any]:
        with cache_lock:
            entries = dict(ram_cache)
            used_bytes = _cache_bytes_locked()
        return {
            "ok": True,
            "storage": "ram_only",
            "cache_bytes": used_bytes,
            "entries": entries,
        }

    @fastapi_app.delete("/api/cache")
    @fastapi_app.post("/api/cache/clear")
    async def clear_cache() -> Dict[str, Any]:
        with cache_lock:
            cleared = len(ram_cache)
            ram_cache.clear()
        return {"ok": True, "cleared": cleared, "cache_bytes": 0}

    @fastapi_app.get("/api/games")
    async def list_games() -> Dict[str, Any]:
        games_list = [
            {
                "id": GAMES[gid]["id"],
                "name": GAMES[gid]["name"],
                "tagline": GAMES[gid]["tagline"],
                "url": GAMES[gid]["url"],
                "input_hint": GAMES[gid]["input_hint"],
                "accent": GAMES[gid]["accent"],
                "coming_soon": bool(GAMES[gid].get("coming_soon")),
            }
            for gid in GAME_ORDER
        ]
        return {"ok": True, "storage": "ram_only", "games": games_list}

    @fastapi_app.get("/api/sample/{game_id}")
    async def get_sample(game_id: str) -> Any:
        if game_id not in GAMES:
            return JSONResponse({"ok": False, "error": "Unknown game."}, status_code=404)
        if GAMES[game_id].get("coming_soon"):
            return JSONResponse(
                {"ok": False, "error": f"{GAMES[game_id]['name']} solver is coming soon."},
                status_code=501,
            )
        sample_text = await run_in_threadpool(_read_sample_text, game_id)
        return {"ok": True, "game": game_id, "input": sample_text}

    @fastapi_app.post("/api/solve/{game_id}")
    async def solve_endpoint(game_id: str, payload: SolveRequest) -> Any:
        if game_id not in GAMES:
            return JSONResponse({"ok": False, "error": "Unknown game."}, status_code=404)
        if GAMES[game_id].get("coming_soon"):
            return JSONResponse(
                {"ok": False, "error": f"{GAMES[game_id]['name']} solver is coming soon."},
                status_code=501,
            )
        try:
            if payload.sample:
                text = await run_in_threadpool(_read_sample_text, game_id)
                source = "sample"
            else:
                text = payload.input
                source = "custom"
            if not text.strip():
                raise ValueError("Please provide a puzzle input.")
            if len(text.encode("utf-8")) > MAX_BODY_BYTES:
                raise ValueError("Request body is too large.")
            result = await run_in_threadpool(solve_game, game_id, text, payload.words)
            with cache_lock:
                ram_cache[game_id] = {
                    "source": source,
                    "result": result,
                    "inputText": text,
                }
                used_bytes = _cache_bytes_locked()
            return {"ok": True, "source": source, "result": result, "cache_bytes": used_bytes}
        except ValueError as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)

    @fastapi_app.post("/api/fetch-and-solve/{game_id}")
    async def fetch_and_solve_endpoint(game_id: str, force: bool = False) -> Any:
        if game_id not in GAMES:
            return JSONResponse({"ok": False, "error": "Unknown game."}, status_code=404)
        if GAMES[game_id].get("coming_soon"):
            return JSONResponse(
                {
                    "ok": False,
                    "status": "coming_soon",
                    "game": game_id,
                    "url": GAMES[game_id]["url"],
                    "message": f"{GAMES[game_id]['name']} solver is coming soon.",
                },
                status_code=200,
            )
        if not force:
            with cache_lock:
                existing = ram_cache.get(game_id)
                used_bytes = _cache_bytes_locked()
            if existing and existing.get("source") == "linkedin_live":
                return {
                    "ok": True,
                    "source": "linkedin_live",
                    "cached": True,
                    "cache_bytes": used_bytes,
                    "game": game_id,
                    "url": GAMES[game_id]["url"],
                    "puzzle_text": existing.get("inputText", ""),
                    "result": existing["result"],
                }
        outcome = await run_in_threadpool(fetcher, game_id)
        if outcome.get("ok") and outcome.get("result"):
            with cache_lock:
                ram_cache[game_id] = {
                    "source": outcome.get("source", "linkedin_live"),
                    "result": outcome["result"],
                    "inputText": outcome.get("puzzle_text", ""),
                }
                used_bytes = _cache_bytes_locked()
            return {**outcome, "cache_bytes": used_bytes}
        return outcome

    @fastapi_app.post("/api/ocr/{game_id}")
    async def ocr_endpoint(game_id: str, payload: OcrRequest) -> Any:
        if game_id not in GAMES:
            return JSONResponse({"ok": False, "error": "Unknown game."}, status_code=404)
        if GAMES[game_id].get("coming_soon"):
            return JSONResponse(
                {"ok": False, "error": f"{GAMES[game_id]['name']} solver is coming soon."},
                status_code=501,
            )
        if len(payload.image.encode("utf-8")) > MAX_OCR_BODY_BYTES:
            return JSONResponse(
                {"ok": False, "error": "Screenshot payload is too large."}, status_code=400
            )
        try:
            ocr_out = await run_in_threadpool(ocr_handler, game_id, payload.image)
            extracted_text = ocr_out["extracted_text"]
            result = None
            auto_solved = False
            solve_error = None
            used_bytes: Optional[int] = None
            try:
                result = await run_in_threadpool(solve_game, game_id, extracted_text)
                auto_solved = True
                with cache_lock:
                    ram_cache[game_id] = {
                        "source": "screenshot",
                        "result": result,
                        "inputText": extracted_text,
                    }
                    used_bytes = _cache_bytes_locked()
            except ValueError as exc:
                solve_error = str(exc)
            return {
                "ok": True,
                "source": "screenshot",
                "extracted_text": extracted_text,
                "token_count": ocr_out.get("token_count", 0),
                "hint": ocr_out.get("hint", ""),
                "auto_solved": auto_solved,
                "result": result,
                "solve_error": solve_error,
                "cache_bytes": used_bytes,
            }
        except ValueError as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)

    return fastapi_app


app = create_app()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Puzzle Desk FastAPI web UI (RAM-only session cache)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args(argv)

    print(f"Puzzle Desk (FastAPI) running at http://{args.host}:{args.port}")
    print(f"API docs: http://{args.host}:{args.port}/docs")
    print(
        "Mode: RAM-only session cache (zero disk persistence, zero cookies, "
        "Cache-Control: no-store)"
    )
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
