# Puzzle Desk — LinkedIn Games Solvers

![Release](https://img.shields.io/badge/release-v1.0.0-101828)
![Live Site](https://img.shields.io/badge/demo-GitHub%20Pages-0b8a5b)
![Python](https://img.shields.io/badge/python-3.11%2B-0066ff)

**Live Demo:** [ramneet-17.github.io/LinkedinGames](https://ramneet-17.github.io/LinkedinGames/) — updated daily via GitHub Actions with a **1-year (365-day) history** and themed calendar picker.

Standalone Python 3 algorithmic solvers and a web dashboard for [LinkedIn daily games](https://www.linkedin.com/games).

Every solver runs independently with its own `verify_solution()` check, unit tests, and CLI. The web app runs both **statically on GitHub Pages** (browsing daily snapshots committed by GitHub Actions) and **locally with FastAPI** (on-demand incognito live fetches, manual input, and RAM-only cache).

> **Disclaimer:** Unofficial personal project, not affiliated with or endorsed by LinkedIn. Public game pages are fetched anonymously without credentials or anti-bot bypasses; if LinkedIn changes its DOM or challenges a request, paste the board instead.

---

## Supported Games

| Game | Status | Solver | Visual Flow |
|---|---|---|---|
| **Queens** | Live | N-Queens + region & no-touching constraints | Color-coded regions, attack rings, logical placement order |
| **Zip** | Live | Hamiltonian path through numbered waypoints & walls | Animated gradient path overlay with wall bars |
| **Mini Sudoku** | Live | 6×6 Sudoku (2×3 boxes) with uniqueness check | Digit highlight + step-by-step naked/hidden singles |
| **Patches** | Live | Exact rectangle partition (numbered & shape-only clues) | Merged islands with inner grid & pinned clue badges |
| **Wend** | Live | Orthogonal letter-grid word tiling | High-contrast snaking word paths + legend focus |
| **Sumbreak** | Live | Merge & wildcard score optimizer | Bubble tiles, chevron indicator, slide-and-pop animation |
| **Tango** | Live | 6×6 Sun/Moon balance, no-3-in-a-row, `=`/`×` edges | Vector Sun/Moon tokens, edge badges, logical step player |
| **Pinpoint** | Coming soon | — | Placeholder card with link to LinkedIn |
| **Crossclimb** | Coming soon | — | Placeholder card with link to LinkedIn |

---

## Key Features

- **Privacy & zero disk storage:** No database, no SQLite, no saved puzzle files, no cookies, no `localStorage`, no `sessionStorage`, and no `IndexedDB` (enforced by automated tests). Every HTTP response sets `Cache-Control: no-store`.
- **RAM-only session cache:** Solved puzzles live strictly in server process memory (live byte size shown in the header). Normal page refreshes keep them; **Clear cache**, hard refresh (`⌘⇧R` / `Ctrl+Shift+R`), or restarting the server flushes them completely.
- **Incognito live fetch:** Classic views (**Queens**, **Zip**, **Mini Sudoku**, **Tango**) load via headless incognito Chrome with a throwaway `--user-data-dir`; newer SDUI views (**Patches**, **Wend**, **Sumbreak**) read the rendered guest board via local CDP.
- **Verified answers:** Every solve independently verifies constraints and checks uniqueness where applicable.
- **Modular, zero-build frontend:** Vanilla ES modules (`web/static/shared.js` + `web/static/renderers/*.js`) with full-width desktop layout, crisp dark/light contrast, keyboard navigation (`[`, `]`, `Esc`, `←`, `→`, `Space`), and one-click answer copy.

---

## Directory Structure

```text
LinkedinGames/
├── queens/                    # Queens solver, sample, tests, README
├── zip/                       # Zip solver, samples, tests, README
├── mini-sudoku/               # Mini Sudoku (6×6) solver, sample, tests, README
├── patches/                   # Patches solver, sample, tests, README
├── wend/                      # Wend solver, sample, tests, README
├── sumbreak/                  # Sumbreak solver, sample, tests, README
├── tango/                     # Tango solver, sample, tests, README
├── web/
│   ├── server.py              # FastAPI app, routes, middleware & RAM-only cache
│   ├── solver_bridge.py       # In-memory bridge & logical hint step builders
│   ├── fetchers.py            # Incognito Chrome DOM/CDP fetchers & parsers
│   ├── build_snapshot.py      # Builds compact minified daily JSON + index.json
│   ├── prune_history.py       # Prunes snapshots older than N days (default: 365)
│   ├── fixtures/              # LinkedIn DOM/SDUI contract fixtures (7 games)
│   ├── test_dom_contracts.py  # Selector & payload contract tests
│   ├── test_server.py         # FastAPI TestClient, snapshot & privacy tests
│   └── static/
│       ├── index.html
│       ├── styles.css
│       ├── app.js             # Core UI controller (live FastAPI + static Pages modes)
│       ├── shared.js          # Shared SVG icons, DOM helper & step controller
│       ├── calendar.js        # Themed light/dark calendar date picker
│       └── renderers/         # One ES module per game
├── .github/workflows/
│   ├── daily-pages.yml        # Daily incognito fetch → snapshots branch → Pages deploy
│   └── prune-history.yml      # Daily cleanup keeping 365 days on snapshots branch
├── pyproject.toml
├── uv.lock
├── .gitignore
└── README.md
```

---

## Requirements

- **uv** and **Python 3.11+**. The project selects Python 3.11 through `.python-version`.
- **Google Chrome** *(optional, required for incognito live fetching from LinkedIn)*

---

## Quick Start

Install [uv](https://docs.astral.sh/uv/), then run these commands from the repository root. If you want to keep an older Python 3.9 virtual environment, rename it before syncing. uv recreates incompatible environments.

```bash
uv sync --locked
uv run --locked python web/run.py --profile local
```

Open `http://127.0.0.1:8000` (interactive OpenAPI docs at `http://127.0.0.1:8000/docs`).

Commit `pyproject.toml` and `uv.lock` together. Use `uv lock --check` to check consistency and `uv sync --locked --no-dev` for a runtime-only installation. The Pages workflows use only the Python standard library for snapshot generation and packaging.

Run with auto-reload during development:

```bash
uv run --locked uvicorn web.server:app --reload
```

Custom host/port:

```bash
uv run --locked python web/server.py --host 127.0.0.1 --port 8080
```

### API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Server health, playable/total game counts, RAM cache usage |
| `GET` | `/api/games` | Metadata for all games (including `coming_soon` flags) |
| `GET` | `/api/cache` | Current in-memory session entries and byte size |
| `DELETE` / `POST` | `/api/cache` · `/api/cache/clear` | Flush the RAM-only session cache |
| `GET` | `/api/sample/{game_id}` | Return a game's built-in sample puzzle text |
| `POST` | `/api/solve/{game_id}` | Solve pasted input or `{ "sample": true }` |
| `POST` | `/api/fetch-and-solve/{game_id}` | Fetch live incognito board and solve (`?force=true` bypasses cache) |

---

## Running Tests

Run all standalone solver suites, web API tests, and DOM contract tests:

```bash
for dir in queens zip mini-sudoku patches wend sumbreak tango web; do
  uv run --locked python -m unittest discover -s "$dir" -v
done
```

## GitHub Actions & Static Pages (1-Year History)

Two GitHub Actions keep the live site ([ramneet-17.github.io/LinkedinGames](https://ramneet-17.github.io/LinkedinGames/)) compact and up to date **without committing bot data to `main`**:

1. **Daily fetch & publish (`.github/workflows/daily-pages.yml`, `01:15 UTC` daily):** Checks out `main` (code) and the dedicated orphan **`snapshots`** branch (data), installs `wamerican` if needed for Wend, runs `web/build_snapshot.py` in headless incognito Chrome, writes minified `history/YYYY-MM-DD.json` (~27 KB raw / ~3.9 KB gzipped per day), refreshes `index.json`, pushes **only to `snapshots`**, and deploys the read-only `dist/pages/` build to **GitHub Pages**.
2. **Retention cleanup (`.github/workflows/prune-history.yml`, `02:30 UTC` daily):** Runs `web/prune_history.py --days 365` on `snapshots`, deletes any snapshot older than 1 year (365 days), refreshes `index.json`, and redeploys Pages when anything is removed.

Both workflows use the static profile. It packages only the viewer, shared rendering assets and snapshot data. The browser never probes the local API. The local profile uses FastAPI and reports connection failures without falling back to snapshots.

### Branch Protection
- `main` is protected by a **PR-only Repository Ruleset** (no direct pushes, 1 approving review required, no force-push, no deletion; only repository admin can bypass PR review).
- Automated daily snapshots live strictly on the orphan `snapshots` branch (`index.json` + `history/YYYY-MM-DD.json`), keeping `main` clean.

> **Note:** GitHub Pages is free on **public** repositories. Also, LinkedIn occasionally challenges automated requests from datacenter/CI IPs — any blocked game is recorded honestly as unavailable instead of failing the workflow.

### Run profiles

Run one command from the repository root after installing dependencies.

| Command | Result |
| --- | --- |
| `uv run --locked python web/run.py --profile local` | Open http://127.0.0.1:8000 for live fetching, samples and manual solving. Choose **Sample** to load an editable example, change it and select **Solve input**. |
| `uv run --locked python web/run.py --profile static` | Open http://127.0.0.1:8090 to preview read-only sample solutions. |
| `uv run --locked python web/run.py --profile static --data-dir _snapshots --build-only` | Build Pages from an existing archive with `index.json` and `history/`. |

The static profile replaces `dist/pages/` on each build. Omit `--build-only` to preview a real archive. The calendar, solution playback and answer copying work without a solver API.

Syntax-check all frontend ES modules (requires Node.js):

```bash
for f in web/static/*.js web/static/renderers/*.js; do
  node --input-type=module --check < "$f" || exit 1
done
```

---

## Using Solvers Standalone

Each solver folder contains a `README.md` with its exact input format and CLI usage:

```bash
uv run --locked python queens/solver.py queens/sample.txt
uv run --locked python zip/solver.py zip/sample.json
uv run --locked python mini-sudoku/solver.py mini-sudoku/sample.txt
uv run --locked python patches/solver.py patches/sample.txt
uv run --locked python wend/solver.py wend/sample.txt
uv run --locked python sumbreak/solver.py sumbreak/sample.txt
uv run --locked python tango/solver.py tango/sample.json
```
