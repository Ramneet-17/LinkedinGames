#!/usr/bin/env python3
"""Build a compact static JSON snapshot + index for GitHub Pages.

Layout under build/snapshots/:
  index.json                 # Shared game metadata + list of available dates (newest first)
  history/YYYY-MM-DD.json    # Minified daily snapshot (entries + optional errors)

Fetches all playable games anonymously via incognito headless Chrome (no credentials,
no cookies, no anti-bot bypass).
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from backend.services.fetchers import fetch_linkedin_puzzle
from backend.services.solver_bridge import (
    GAME_ORDER,
    GAMES,
    PLAYABLE_GAME_ORDER,
    _read_sample_text,
    solve_game,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / "build" / "snapshots"
PUZZLE_TZ = ZoneInfo("America/Los_Angeles")
EDITION_ANCHOR_DATE = date(2027, 1, 1)
EDITION_ANCHORS: Dict[str, int] = {
    "queens": 976,
    "zip": 655,
    "mini-sudoku": 508,
    "patches": 290,
    "wend": 207,
    "sumbreak": 45,
    "tango": 816,
}


def pacific_today(now: Optional[datetime] = None) -> str:
    """Return the active LinkedIn puzzle date in Pacific Time (resets 00:00 PT)."""
    ref = now if now is not None else datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    return ref.astimezone(PUZZLE_TZ).strftime("%Y-%m-%d")


def edition_number(game_id: str, day_str: str) -> Optional[int]:
    """Compute a game's daily edition number relative to the 2027-01-01 PT anchor."""
    anchor = EDITION_ANCHORS.get(game_id)
    if anchor is None or not _is_iso_date(day_str):
        return None
    return anchor + (date.fromisoformat(day_str) - EDITION_ANCHOR_DATE).days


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


def _dump_compact(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _compact_entry(
    source: str,
    result: Dict[str, Any],
    input_text: str,
    number: Optional[int] = None,
) -> Dict[str, Any]:
    """Keep everything the renderers need without wasting bytes on unused fields."""
    entry: Dict[str, Any] = {"source": source, "result": result}
    if number is not None:
        entry["number"] = number
    if input_text:
        entry["inputText"] = input_text
    return entry


def _is_retryable_failure(status: str, message: str) -> bool:
    """Retry transient network/error failures and empty rendered DOMs, never anti-bot gates."""
    if status in {"error", "network_error"}:
        return True
    return status == "requires_browser" and "found 0" in message.lower()


def _load_existing_snapshot(day_path: Path) -> Optional[Dict[str, Any]]:
    if not day_path.is_file():
        return None
    try:
        data = json.loads(day_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _is_verified_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    result = entry.get("result")
    return isinstance(result, dict) and result.get("verified") is True


def _merge_same_day_live_entries(
    snapshot: Dict[str, Any],
    existing: Optional[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[str]]:
    """Carry forward verified entries from an earlier same-day live snapshot on failure."""
    if (
        not existing
        or snapshot.get("kind") != "live"
        or existing.get("kind") != "live"
        or existing.get("date") != snapshot.get("date")
    ):
        return snapshot, []

    existing_entries = existing.get("entries")
    if not isinstance(existing_entries, dict):
        return snapshot, []

    merged_entries: Dict[str, Dict[str, Any]] = dict(snapshot.get("entries") or {})
    merged_errors: Dict[str, Dict[str, str]] = dict(snapshot.get("errors") or {})
    preserved: List[str] = []

    for gid in PLAYABLE_GAME_ORDER:
        if gid in merged_entries:
            continue
        prev = existing_entries.get(gid)
        if _is_verified_entry(prev):
            merged_entries[gid] = prev
            merged_errors.pop(gid, None)
            preserved.append(gid)

    if not preserved:
        return snapshot, []

    merged: Dict[str, Any] = {**snapshot, "entries": merged_entries}
    if merged_errors:
        merged["errors"] = merged_errors
    else:
        merged.pop("errors", None)
    return merged, preserved


def _find_previous_live_snapshot(data_dir: Path, day: str) -> Optional[Dict[str, Any]]:
    history_dir = data_dir / "history"
    if not history_dir.is_dir():
        return None
    prev_paths = sorted(
        (p for p in history_dir.glob("*.json") if _is_iso_date(p.stem) and p.stem < day),
        key=lambda p: p.stem,
        reverse=True,
    )
    for path in prev_paths:
        data = _load_existing_snapshot(path)
        if data and data.get("kind") == "live":
            return data
    return None


def is_stale_rollover(
    snapshot: Dict[str, Any],
    previous: Optional[Dict[str, Any]],
) -> bool:
    """Return True when every fetched live board still matches the previous day's snapshot."""
    if not previous or snapshot.get("kind") != "live" or previous.get("kind") != "live":
        return False
    cur_entries = snapshot.get("entries") or {}
    prev_entries = previous.get("entries") or {}
    compared = 0
    for gid, entry in cur_entries.items():
        if not isinstance(entry, dict):
            continue
        cur_input = entry.get("inputText")
        if not cur_input:
            continue
        compared += 1
        prev_entry = prev_entries.get(gid)
        if not isinstance(prev_entry, dict) or prev_entry.get("inputText") != cur_input:
            return False
    return compared > 0


def build_snapshot(
    fetcher: Callable[[str], Dict[str, Any]] = fetch_linkedin_puzzle,
    *,
    samples_only: bool = False,
    date_str: Optional[str] = None,
    retries: int = 1,
    retry_delay: float = 0.0,
    existing: Optional[Dict[str, Any]] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """Build a single compact daily snapshot without crashing on individual failures.

    When `existing` is a same-day live snapshot and `force` is False, already-verified
    entries are reused directly without re-fetching them from LinkedIn.
    """
    now = datetime.now(timezone.utc)
    day = date_str or pacific_today(now)
    entries: Dict[str, Dict[str, Any]] = {}
    errors: Dict[str, Dict[str, str]] = {}
    max_attempts = 1 + max(0, retries)
    can_reuse = (
        not samples_only
        and not force
        and existing is not None
        and existing.get("kind") == "live"
        and existing.get("date") == day
        and isinstance(existing.get("entries"), dict)
    )
    existing_entries = existing.get("entries", {}) if can_reuse and existing else {}

    for gid in PLAYABLE_GAME_ORDER:
        if samples_only:
            try:
                text = _read_sample_text(gid)
                result = solve_game(gid, text)
                entries[gid] = _compact_entry("sample", result, text)
            except Exception as exc:  # noqa: BLE001
                errors[gid] = {"status": "error", "message": str(exc)}
            continue

        if can_reuse and _is_verified_entry(existing_entries.get(gid)):
            entries[gid] = existing_entries[gid]
            continue

        for attempt in range(max_attempts):
            try:
                outcome = fetcher(gid)
            except Exception as exc:  # noqa: BLE001
                status = "error"
                message = str(exc)
            else:
                if outcome.get("ok") and outcome.get("result"):
                    entries[gid] = _compact_entry(
                        str(outcome.get("source", "linkedin_live")),
                        outcome["result"],
                        str(outcome.get("puzzle_text", "")),
                        number=edition_number(gid, day),
                    )
                    break
                status = str(outcome.get("status", "unavailable"))
                message = str(
                    outcome.get("message")
                    or outcome.get("error")
                    or "Could not fetch today's puzzle."
                )

            if attempt + 1 < max_attempts and _is_retryable_failure(status, message):
                if retry_delay > 0:
                    time.sleep(retry_delay)
                continue

            errors[gid] = {"status": status, "message": message}
            break

    snapshot: Dict[str, Any] = {
        "date": day,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "kind": "sample" if samples_only else "live",
        "entries": entries,
    }
    if errors:
        snapshot["errors"] = errors
    return snapshot


def write_snapshot_to_history(data_dir: Path, snapshot: Dict[str, Any]) -> Path:
    """Write the compact daily file and refresh data/index.json."""
    history_dir = data_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)

    day = snapshot["date"]
    day_path = history_dir / f"{day}.json"
    merged, _ = _merge_same_day_live_entries(snapshot, _load_existing_snapshot(day_path))
    day_path.write_text(_dump_compact(merged), encoding="utf-8")

    refresh_index(data_dir)
    return day_path


def refresh_index(data_dir: Path) -> Dict[str, Any]:
    """Scan data/history/YYYY-MM-DD.json and write compact data/index.json."""
    history_dir = data_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    dates = sorted(
        (p.stem for p in history_dir.glob("*.json") if _is_iso_date(p.stem)),
        reverse=True,
    )
    index_payload = {
        "mode": "static_snapshot",
        "latest": dates[0] if dates else None,
        "dates": dates,
        "games": _games_metadata(),
    }
    (data_dir / "index.json").write_text(_dump_compact(index_payload), encoding="utf-8")
    return index_payload


def _is_iso_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return len(value) == 10
    except ValueError:
        return False


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch and solve today's puzzles into compact static JSON with history."
    )
    parser.add_argument(
        "--data-dir",
        default=str(DEFAULT_DATA_DIR),
        help="Destination data directory (default: build/snapshots)",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Override snapshot date (YYYY-MM-DD, defaults to Pacific Time today).",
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
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-fetch all games even if already verified for the target date.",
    )
    args = parser.parse_args(argv)

    if args.date and not _is_iso_date(args.date):
        parser.error("--date must be formatted as YYYY-MM-DD")

    data_dir = Path(args.data_dir)
    target_date = args.date or pacific_today()
    existing = _load_existing_snapshot(data_dir / "history" / f"{target_date}.json")
    reused_set = set()
    if (
        not args.samples_only
        and not args.force
        and existing
        and existing.get("kind") == "live"
        and existing.get("date") == target_date
        and isinstance(existing.get("entries"), dict)
    ):
        reused_set = {
            gid
            for gid in PLAYABLE_GAME_ORDER
            if _is_verified_entry(existing["entries"].get(gid))
        }
        if len(reused_set) == len(PLAYABLE_GAME_ORDER):
            print(
                f"All {len(reused_set)}/{len(PLAYABLE_GAME_ORDER)} games already verified "
                f"for {target_date}; skipping fetch and write."
            )
            return 0

    snapshot = build_snapshot(
        samples_only=args.samples_only,
        date_str=target_date,
        retry_delay=2.0,
        existing=existing,
        force=args.force,
    )
    merged, fallback_preserved = _merge_same_day_live_entries(snapshot, existing)
    if not args.samples_only and not existing:
        previous = _find_previous_live_snapshot(data_dir, merged["date"])
        if is_stale_rollover(merged, previous):
            print(
                f"STALE: all {len(merged['entries'])} fetched boards for {merged['date']} "
                f"still match {previous['date']}; LinkedIn has not rolled over yet. Skipping write."
            )
            return 0
    fallback_set = set(fallback_preserved)
    kept_set = reused_set | fallback_set
    raw_errors = snapshot.get("errors", {})
    day_path = write_snapshot_to_history(data_dir, merged)

    ok_count = len(merged["entries"])
    total = len(PLAYABLE_GAME_ORDER)
    size_kb = day_path.stat().st_size / 1024
    kept_note = f", {len(kept_set)} kept from earlier" if kept_set else ""
    print(
        f"Snapshot written to {day_path} ({size_kb:.1f} KB compact, "
        f"{ok_count}/{total} solved{kept_note}, date={merged['date']})"
    )
    for gid in PLAYABLE_GAME_ORDER:
        if gid in reused_set:
            print(f"  KEPT {gid}: already verified today, skipped re-fetch")
        elif gid in fallback_set:
            err = raw_errors.get(gid, {})
            print(
                f"  KEPT {gid}: carried forward after fetch failure "
                f"([{err.get('status')}] {err.get('message')})"
            )
        elif gid in merged["entries"]:
            ms = merged["entries"][gid]["result"].get("elapsed_ms")
            print(f"  OK   {gid}: solved in {ms} ms")
        else:
            err = merged.get("errors", {}).get(gid, {})
            print(f"  FAIL {gid}: [{err.get('status')}] {err.get('message')}")

    if ok_count == 0 and not args.allow_empty:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
