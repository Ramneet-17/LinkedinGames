# LinkedIn Games Solvers

Zero-dependency Python 3 solvers and a **stateless** local web UI for [LinkedIn daily games](https://www.linkedin.com/games), organized into one subfolder per game.

## Games

| Subfolder | Game | Status |
| :--- | :--- | :--- |
| [`queens/`](./queens/) | Queens | Implemented |
| [`zip/`](./zip/) | Zip | Implemented |
| [`mini-sudoku/`](./mini-sudoku/) | Mini Sudoku | Implemented |
| [`patches/`](./patches/) | Patches | Implemented |
| [`wend/`](./wend/) | Wend | Implemented |
| [`sumbreak/`](./sumbreak/) | Sumbreak | Implemented |
| [`web/`](./web/) | Stateless Web UI | Implemented |

## Web UI (Zero Storage)

```bash
python3 web/server.py
```

Then open `http://127.0.0.1:8000` in your browser. See [`web/README.md`](./web/README.md) for details on the zero-storage guarantee and live-fetch behavior.

## Running Tests

```bash
for dir in queens zip mini-sudoku patches wend sumbreak web; do
  python3 -m unittest discover -s "$dir" -v
done
```
