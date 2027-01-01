# LinkedIn Games Solvers

Zero-dependency Python 3 solvers for [LinkedIn daily games](https://www.linkedin.com/games), organized into one subfolder per game.

## Games

| Subfolder | Game | Status |
| :--- | :--- | :--- |
| [`queens/`](./queens/) | Queens | Implemented |
| [`zip/`](./zip/) | Zip | Implemented |
| [`mini-sudoku/`](./mini-sudoku/) | Mini Sudoku | Implemented |
| [`patches/`](./patches/) | Patches | Implemented |
| [`wend/`](./wend/) | Wend | Implemented |
| [`sumbreak/`](./sumbreak/) | Sumbreak | Implemented |

## Running Tests

```bash
for dir in queens zip mini-sudoku patches wend sumbreak; do
  python3 -m unittest discover -s "$dir" -v
done
```
