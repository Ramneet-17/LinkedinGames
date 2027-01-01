# LinkedIn Games Solver Web UI

Zero-dependency, **stateless** local web dashboard for all 6 implemented solvers: **Queens**, **Zip**, **Mini Sudoku**, **Patches**, **Wend**, and **Sumbreak**.

## Start the Server

```bash
python3 web/server.py
```

Open `http://127.0.0.1:8000` in your browser.

Custom host/port:

```bash
python3 web/server.py --host 127.0.0.1 --port 8080
```

## Zero-Storage & Incognito Guarantee

- **Zero credentials / incognito fetching:** live fetch uses a fresh cookie-free `urllib.request.build_opener()` (no `HTTPCookieProcessor`, no `Cookie`, no `Authorization`, no `li_at` session tokens, and no browser profile reuse).
- **Zero persistence:** no database, no SQLite, no saved puzzle files, no temp files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB`.
- Every HTTP response sets `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` and `Pragma: no-cache`.
- Each solve runs in memory using the repo's solver modules (`queens/`, `zip/`, `mini-sudoku/`, `patches/`, `wend/`, `sumbreak/`), independently runs `verify_solution()`, returns JSON, and discards the puzzle immediately.

## Live Fetch Note

- **Queens, Zip, and Mini Sudoku** fetch **live today's boards** in a throwaway incognito headless Chrome session (`--headless=new --incognito --user-data-dir=<temp>`, deleted immediately after exit) against LinkedIn's public `/games/view/<game>/desktop/?skipStartScreen=true` pages — **zero credentials, zero cookies, zero saved profile, and zero external Python packages**. Boards are parsed with Python's `html.parser` and solved + verified in memory.
- **Patches, Wend, and Sumbreak** redirect to the LinkedIn Games hub in incognito guest mode rather than exposing a board. Use **Screenshot OCR** (click to upload, drag & drop, or press `⌘V` / `Ctrl+V` to paste a screenshot right inside the workspace), **Paste Board**, or **Solve Sample**.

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
