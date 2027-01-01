#!/usr/bin/env python3
"""Delete static puzzle snapshots older than N days (default: 365) and refresh index.json."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

WEB_DIR = Path(__file__).resolve().parent
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))

from build_snapshot import DEFAULT_DATA_DIR, _is_iso_date, refresh_index  # noqa: E402


def prune_history(
    data_dir: Path,
    *,
    keep_days: int = 365,
    today: Optional[date] = None,
) -> List[str]:
    """Remove history/YYYY-MM-DD.json files older than keep_days (inclusive of today).

    For example, with keep_days=7 and today=2027-01-07, files from 2027-01-01 through
    2027-01-07 are kept and 2026-12-31 or older are deleted.
    """
    if keep_days < 1:
        raise ValueError("keep_days must be at least 1.")

    ref_day = today or datetime.now(timezone.utc).date()
    cutoff = ref_day - timedelta(days=keep_days - 1)
    history_dir = data_dir / "history"
    removed: List[str] = []

    if history_dir.is_dir():
        for path in sorted(history_dir.glob("*.json")):
            if not _is_iso_date(path.stem):
                continue
            file_day = datetime.strptime(path.stem, "%Y-%m-%d").date()
            if file_day < cutoff:
                path.unlink()
                removed.append(path.stem)

    refresh_index(data_dir)
    return removed


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prune static puzzle history files older than N days."
    )
    parser.add_argument(
        "--data-dir",
        default=str(DEFAULT_DATA_DIR),
        help="Snapshot data directory (default: web/static/data)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Number of days of history to keep (inclusive of today, default: 365).",
    )
    args = parser.parse_args(argv)

    removed = prune_history(Path(args.data_dir), keep_days=args.days)
    if removed:
        print(f"Pruned {len(removed)} snapshot(s) older than {args.days} days: {', '.join(removed)}")
    else:
        print(f"No snapshots older than {args.days} days to prune.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
