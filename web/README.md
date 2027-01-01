# Puzzle Desk — LinkedIn Games Solver Web UI

**FastAPI + Uvicorn**, **stateless** local web dashboard for all 6 implemented solvers: **Queens**, **Zip**, **Mini Sudoku**, **Patches**, **Wend**, and **Sumbreak**.

## Start the Server

```bash
.venv/bin/python web/server.py
```

Or with auto-reload during development:

```bash
.venv/bin/uvicorn web.server:app --reload
```

Open `http://127.0.0.1:8000` (interactive OpenAPI docs at `http://127.0.0.1:8000/docs`).

Custom host/port:

```bash
.venv/bin/python web/server.py --host 127.0.0.1 --port 8080
```

## Zero-Storage & Incognito Guarantee

- **Zero credentials / incognito fetching:** live fetch uses a fresh cookie-free `urllib.request.build_opener()` (no `HTTPCookieProcessor`, no `Cookie`, no `Authorization`, no `li_at` session tokens, and no browser profile reuse).
- **Zero persistence:** no database, no SQLite, no saved puzzle files, no temp files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB`.
- Every HTTP response sets `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` and `Pragma: no-cache`.
- Each solve runs in memory using the repo's solver modules (`queens/`, `zip/`, `mini-sudoku/`, `patches/`, `wend/`, `sumbreak/`), independently runs `verify_solution()`, returns JSON, and discards the puzzle immediately.

## Live Fetch Note

All **6 games** fetch **live today's boards** inside a throwaway incognito headless Chrome session (`--headless=new --incognito --user-data-dir=<temp>`, deleted immediately after exit) with **zero credentials, zero cookies, zero saved profile, and zero spoofing**:

- **Queens, Zip, and Mini Sudoku** load LinkedIn's public `/games/view/<game>/desktop/?skipStartScreen=true` pages and parse the DOM with Python's `html.parser`.
- **Patches, Wend, and Sumbreak** open LinkedIn's public `/games/<game>/` start screen, wait for guest initialization, click the public **Start game** link in the same incognito tab, and read the rendered `GamePlayGuestDesktopPage` DOM / SVG tiles over local CDP WebSocket.

**Local Screenshot OCR**, **Paste Board**, and **Solve Sample** remain available inside the workspace too.

## Local Screenshot OCR (Zero Storage)

`POST /api/ocr/<game>` uses macOS's built-in **Vision framework** (`web/ocr_vision.swift` via `/usr/bin/swift`) to read numbers, operators (`+2`, `x2`, `-1`), and letters **100% locally** with no cloud calls and no third-party packages. Uploaded image bytes are processed in a throwaway temporary directory and deleted immediately after OCR finishes.

- Works best with a tightly cropped screenshot of the puzzle grid.
- For **Patches**, numeric clues default to shape `A` (any) when icons aren't text — update any `S` (square), `W` (wide), or `T` (tall) clues if needed and click **Solve in Memory**.
- For **Wend**, replace empty `.` tiles with `#` for dark blocked cells and verify the `lengths:` line before solving.

## Visual Renderers

- **Queens:** color-coded region grid with queen crowns and coordinates.
- **Zip:** thick wall borders, waypoints, and continuous SVG path overlay.
- **Mini Sudoku:** 6×6 grid with bold 2×3 box borders distinguishing clues from solved digits.
- **Patches:** merged color-coded rectangles with area/shape clues (`S`, `W`, `T`, `A`) and legend.
- **Wend:** letter grid with blocked cells, color-coded snaking SVG paths, and word list.
- **Sumbreak:** interactive step-by-step board player showing every merge down to the final tile.

## Tests

```bash
python3 -m unittest discover -s web -v
```
