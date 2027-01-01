#!/usr/bin/env python3
"""Build a static JSON snapshot of today's LinkedIn puzzles for GitHub Pages.

Fetches all playable games anonymously via incognito headless Chrome (no credentials,
no cookies, no anti-bot bypass) and writes a self-contained snapshot JSON matching
the shape consumed by web/static/app.js in static mode.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

WEB_DIR = Path(__file__).resolve().parent
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))

from fetchers import fetch_linkedin_puzzle  # noqa: E402
from solver_bridge import (  # noqa: E402
    GAME_ORDER,
    GAMES,
    PLAYABLE_GAME_ORDER,
    _read_sample_text,
    solve_game,
)


def _games_metadata() -> List[Dict[str, Any]]:
    return [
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


def build_snapshot(
    fetcher: Callable[[str], Dict[str, Any]] = fetch_linkedin_puzzle,
    *,
    samples_only: bool = False,
) -> Dict[str, Any]:
    """Build the snapshot payload without crashing on individual game failures."""
    now = datetime.now(timezone.utc)
    entries: Dict[str, Dict[str, Any]] = {}
    errors: Dict[str, Dict[str, str]] = {}

    for gid in PLAYABLE_GAME_ORDER:
        if samples_only:
            try:
                text = _read_sample_text(gid)
                result = solve_game(gid, text)
                entries[gid] = {
                    "source": "sample",
                    "result": result,
                    "inputText": text,
                }
            except Exception as exc:  # noqa: BLE001
                errors[gid] = {"status": "error", "message": str(exc)}
            continue

        outcome = fetcher(gid)
        if outcome.get("ok") and outcome.get("result"):
            entries[gid] = {
                "source": outcome.get("source", "linkedin_live"),
                "result": outcome["result"],
                "inputText": outcome.get("puzzle_text", ""),
            }
        else:
            errors[gid] = {
                "status": str(outcome.get("status", "unavailable")),
                "message": str(
                    outcome.get("message")
                    or outcome.get("error")
                    or "Could not fetch today's puzzle."
                ),
            }

    return {
        "mode": "static_snapshot",
        "snapshot_kind": "sample" if samples_only else "linkedin_live",
        "date": now.strftime("%Y-%m-%d"),
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "games": _games_metadata(),
        "entries": entries,
        "errors": errors,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch and solve today's puzzles into a static JSON snapshot."
    )
    parser.add_argument(
        "--output",
        default=str(WEB_DIR / "static" / "data" / "today.json"),
        help="Destination JSON path (default: web/static/data/today.json)",
    )
    parser.add_argument(
        "--samples-only",
        action="store_true",
        help="Build snapshot from local sample puzzles instead of fetching LinkedIn.",
    )
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Exit 0 even if zero live games could be fetched (stores honest error statuses).",
    )
    args = parser.parse_args(argv)

    snapshot = build_snapshot(samples_only=args.samples_only)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    ok_count = len(snapshot["entries"])
    total = len(PLAYABLE_GAME_ORDER)
    print(f"Snapshot written to {out_path} ({ok_count}/{total} solved, date={snapshot['date']})")
    for gid in PLAYABLE_GAME_ORDER:
        if gid in snapshot["entries"]:
            ms = snapshot["entries"][gid]["result"].get("elapsed_ms")
            print(f"  OK   {gid}: solved in {ms} ms")
        else:
            err = snapshot["errors"].get(gid, {})
            print(f"  FAIL {gid}: [{err.get('status')}] {err.get('message')}")

    if ok_count == 0 and not args.allow_empty:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
