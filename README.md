# Puzzle Desk — LinkedIn Games Solvers

FastAPI web app (**incognito, RAM-only session cache, zero disk persistence**) and standalone Python 3 solvers for seven [LinkedIn daily games](https://www.linkedin.com/games) (with **Pinpoint** and **Crossclimb** listed as coming soon).

## Directory Structure

```text
LinkedinGames/
├── queens/          # Queens solver, sample, tests, README
├── zip/             # Zip solver, samples, tests, README
├── mini-sudoku/     # Mini Sudoku (6×6, 2×3 boxes) solver, sample, tests, README
├── patches/         # Patches (numbered + unnumbered shape clues) solver, tests, README
├── wend/            # Wend (letter-grid tiling) solver, sample, tests, README
├── sumbreak/        # Sumbreak (merge & wildcard optimizer) solver, sample, tests, README
├── tango/           # Tango (Sun/Moon balance + edge constraints) solver, sample, tests, README
├── web/
│   ├── server.py         # FastAPI app entrypoint, middleware & RAM-only session cache
│   ├── solver_bridge.py  # In-memory bridge to all 7 solvers (+ Queens, Sudoku & Tango flows)
│   ├── fetchers.py       # Incognito Chrome DOM & CDP fetchers/parsers
│   ├── ocr.py            # Local macOS Vision OCR + Pillow preprocessing
│   ├── ocr_vision.swift  # Native Swift Vision helper
│   ├── fixtures/         # LinkedIn DOM/SDUI contract fixtures (7 games)
│   ├── test_dom_contracts.py  # Contract tests for parser selectors & payloads
│   ├── test_server.py    # FastAPI TestClient suite
│   └── static/           # index.html, styles.css, app.js, shared.js, renderers/*.js
├── requirements.txt
└── README.md
```

## Quick Start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python web/server.py
```

Open `http://127.0.0.1:8000` (OpenAPI docs at `http://127.0.0.1:8000/docs`).

Or run with auto-reload:

```bash
.venv/bin/uvicorn web.server:app --reload
```

## Running Tests

```bash
for dir in queens zip mini-sudoku patches wend sumbreak tango web; do
  .venv/bin/python -m unittest discover -s "$dir" -v
done
```
