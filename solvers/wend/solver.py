#!/usr/bin/env python3
"""Solver for LinkedIn Wend puzzles.

Rules:
- R x C letter grid with optional blocked/wall cells ('#', '.', or '_').
- Given a multiset of target word lengths whose sum equals the number of
  active letter cells.
- Each word is formed by a simple path of orthogonally adjacent letter cells
  (up, down, left, right only; no diagonals; no reusing a cell within a word;
  no passing through blocked cells).
- Exact tiling: every active letter cell belongs to exactly one word
  (no leftovers, no overlaps).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

DEFAULT_DICT_PATH = "/usr/share/dict/words"
WALL_CHARS = {"#", ".", "_"}
_TRIE_END = ""

Grid = List[List[Optional[str]]]  # None for blocked/wall cells, uppercase A-Z otherwise
Coord = Tuple[int, int]
PlacedWord = Tuple[str, List[Coord]]
Solution = List[PlacedWord]


def _popcount(x: int) -> int:
    """Return number of set bits (compatible with Python 3.9+)."""
    return bin(x).count("1")


def _parse_lengths_tokens(tokens: Sequence[str]) -> List[int]:
    """Parse positive integer word lengths from a sequence of tokens."""
    lengths: List[int] = []
    for tok in tokens:
        if not tok:
            continue
        try:
            val = int(tok)
        except ValueError as exc:
            raise ValueError(f"Invalid word length '{tok}': expected a positive integer.") from exc
        if val <= 0:
            raise ValueError(f"Word lengths must be positive integers, got {val}.")
        lengths.append(val)
    if not lengths:
        raise ValueError("At least one target word length must be provided.")
    return lengths


def parse_lengths(text: str) -> List[int]:
    """Parse target word lengths from a string like '3 4 5' or '3, 4, 5'."""
    cleaned = text.replace(",", " ")
    return _parse_lengths_tokens(cleaned.split())


def _normalize_row_tokens(tokens: Sequence[str], row_idx: int) -> List[Optional[str]]:
    row: List[Optional[str]] = []
    for tok in tokens:
        ch = tok.strip()
        if len(ch) != 1:
            raise ValueError(
                f"Row {row_idx + 1}: expected single-character cells, got '{tok}'."
            )
        if ch in WALL_CHARS:
            row.append(None)
        elif ch.isascii() and ch.isalpha():
            row.append(ch.upper())
        else:
            raise ValueError(
                f"Row {row_idx + 1}: invalid cell character '{ch}' "
                f"(use ASCII letters A-Z, or '#', '.', '_' for blocked cells)."
            )
    return row


def _parse_grid_lines(raw_lines: Sequence[str]) -> Grid:
    grid: Grid = []
    for r, line in enumerate(raw_lines):
        if "," in line:
            tokens = [tok.strip() for tok in line.split(",") if tok.strip()]
        elif any(ch.isspace() for ch in line):
            tokens = line.split()
        else:
            tokens = list(line)
        grid.append(_normalize_row_tokens(tokens, r))
    return grid


def validate_grid(grid: Grid) -> None:
    """Validate grid dimensions and cell values."""
    if not grid:
        raise ValueError("Input grid is empty.")
    cols = len(grid[0])
    if cols == 0:
        raise ValueError("Grid rows cannot be empty.")
    active = 0
    for r, row in enumerate(grid):
        if len(row) != cols:
            raise ValueError(
                f"Grid must be rectangular ({len(grid)}x{cols}), "
                f"but row {r + 1} has {len(row)} columns."
            )
        for cell in row:
            if cell is None:
                continue
            if len(cell) != 1 or not (cell.isascii() and cell.isalpha() and cell.isupper()):
                raise ValueError(
                    f"Invalid cell value {cell!r} at row {r + 1}: expected uppercase A-Z or None."
                )
            active += 1
    if active == 0:
        raise ValueError("Grid must contain at least one active letter cell.")


def validate_puzzle(grid: Grid, lengths: Sequence[int]) -> None:
    """Validate grid and target word lengths together."""
    validate_grid(grid)
    if not lengths:
        raise ValueError("At least one target word length must be provided.")
    for val in lengths:
        if not isinstance(val, int) or isinstance(val, bool) or val <= 0:
            raise ValueError(f"Word lengths must be positive integers, got {val!r}.")
    active_count = sum(1 for row in grid for cell in row if cell is not None)
    total_len = sum(lengths)
    if total_len != active_count:
        raise ValueError(
            f"Sum of target word lengths ({total_len}) does not match "
            f"active letter cell count ({active_count})."
        )


def parse_puzzle(
    text: str,
    lengths_override: Optional[Sequence[int]] = None,
) -> Tuple[Grid, List[int]]:
    """Parse a Wend puzzle from plain text or JSON.

    Plain text format:
    - Rows of letters (compact like 'APPLE' or space-/comma-separated),
      with '#', '.', or '_' for blocked cells.
    - Optional line such as 'lengths: 3 4 5' or 'lengths: 3, 4, 5'.

    JSON format (when input starts with '{'):
    - {"grid": ["APPLE", "..."], "lengths": [3, 4, 5]}
      ('grid' may also be a list of lists of single-character strings.)
    """
    stripped = text.strip()
    if not stripped:
        raise ValueError("Input puzzle is empty.")

    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON input: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON input must be an object with 'grid' and 'lengths'.")
        raw_grid = data.get("grid")
        if not isinstance(raw_grid, list) or not raw_grid:
            raise ValueError("JSON field 'grid' must be a non-empty list.")
        grid: Grid = []
        for r, row in enumerate(raw_grid):
            if isinstance(row, str):
                line = row.strip()
                if "," in line:
                    tokens = [t.strip() for t in line.split(",") if t.strip()]
                elif any(ch.isspace() for ch in line):
                    tokens = line.split()
                else:
                    tokens = list(line)
            elif isinstance(row, list):
                tokens = [str(item) for item in row]
            else:
                raise ValueError(f"JSON grid row {r + 1} must be a string or list.")
            grid.append(_normalize_row_tokens(tokens, r))

        if lengths_override is not None:
            lengths = list(lengths_override)
        else:
            raw_lengths = data.get("lengths")
            if raw_lengths is None:
                raise ValueError(
                    "Target word lengths missing: provide 'lengths' in JSON or pass --lengths."
                )
            if not isinstance(raw_lengths, list) or not all(
                isinstance(x, int) and not isinstance(x, bool) for x in raw_lengths
            ):
                raise ValueError("JSON field 'lengths' must be a list of integers.")
            lengths = list(raw_lengths)
        validate_puzzle(grid, lengths)
        return grid, lengths

    grid_lines: List[str] = []
    parsed_lengths: Optional[List[int]] = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lower = line.lower()
        if lower.startswith("lengths:") or lower.startswith("lengths="):
            sep = ":" if ":" in line else "="
            rhs = line.split(sep, 1)[1].strip()
            parsed_lengths = parse_lengths(rhs)
        elif parsed_lengths is not None:
            raise ValueError(f"Unexpected content after lengths line: '{line}'.")
        else:
            grid_lines.append(line)

    if not grid_lines:
        raise ValueError("Input grid is empty.")

    grid = _parse_grid_lines(grid_lines)
    if lengths_override is not None:
        lengths = list(lengths_override)
    elif parsed_lengths is not None:
        lengths = parsed_lengths
    else:
        raise ValueError(
            "Target word lengths missing: add a 'lengths: ...' line or pass --lengths."
        )

    validate_puzzle(grid, lengths)
    return grid, lengths


def load_dictionary(
    path: Optional[str] = None,
    words: Optional[Iterable[str]] = None,
    lengths: Optional[Iterable[int]] = None,
) -> Set[str]:
    """Load and normalize uppercase pure-ASCII alphabetic words.

    If `words` is provided, those words are used directly. Otherwise reads from
    `path` (defaulting to `/usr/share/dict/words`). When `lengths` is given,
    only words whose length is in that set are kept.
    """
    length_filter = set(lengths) if lengths is not None else None
    result: Set[str] = set()

    if words is not None:
        for raw in words:
            w = raw.strip()
            if w and w.isascii() and w.isalpha():
                if length_filter is None or len(w) in length_filter:
                    result.add(w.upper())
        return result

    dict_path = Path(path or DEFAULT_DICT_PATH)
    if not dict_path.is_file():
        raise FileNotFoundError(
            f"Dictionary file not found: {dict_path}. "
            f"Pass --dict PATH or --words w1,w2,..."
        )

    with dict_path.open("r", encoding="utf-8", errors="ignore") as fh:
        for raw in fh:
            w = raw.strip()
            if w and w.isascii() and w.isalpha():
                if length_filter is None or len(w) in length_filter:
                    result.add(w.upper())
    return result


def _build_grid_graph(
    grid: Grid,
) -> Tuple[List[Coord], List[str], List[List[int]], List[int]]:
    """Map active cells to compact indices 0..M-1 and build orthogonal adjacency."""
    rows = len(grid)
    cols = len(grid[0])
    coord_to_idx: Dict[Coord, int] = {}
    coords: List[Coord] = []
    letters: List[str] = []

    for r in range(rows):
        for c in range(cols):
            ch = grid[r][c]
            if ch is not None:
                coord_to_idx[(r, c)] = len(coords)
                coords.append((r, c))
                letters.append(ch)

    m = len(coords)
    adj: List[List[int]] = [[] for _ in range(m)]
    adj_mask: List[int] = [0] * m
    for idx, (r, c) in enumerate(coords):
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nidx = coord_to_idx.get((r + dr, c + dc))
            if nidx is not None:
                adj[idx].append(nidx)
                adj_mask[idx] |= 1 << nidx

    return coords, letters, adj, adj_mask


def _build_trie(
    dictionary: Iterable[str],
    target_lengths: Set[int],
    grid_letter_counts: Counter,
) -> Dict[str, object]:
    """Build a compact dict trie filtered to target lengths and grid letters."""
    root: Dict[str, object] = {}
    for raw in dictionary:
        w = raw.strip().upper()
        if len(w) not in target_lengths or not (w.isascii() and w.isalpha()):
            continue
        # Quick reject if word requires more copies of a letter than the grid has.
        needed = Counter(w)
        if any(cnt > grid_letter_counts.get(ch, 0) for ch, cnt in needed.items()):
            continue
        node = root
        for ch in w:
            nxt = node.get(ch)
            if nxt is None:
                nxt = {}
                node[ch] = nxt
            node = nxt  # type: ignore[assignment]
        node[_TRIE_END] = w
    return root


def _enumerate_placements(
    grid: Grid,
    target_lengths: Set[int],
    dictionary: Iterable[str],
) -> Tuple[List[Coord], List[int], Dict[int, Dict[int, List[Tuple[str, Tuple[int, ...]]]]]]:
    """Find all valid (mask -> [(word, cell_path), ...]) placements per target length.

    Duplicate (mask, word) entries (e.g. from repeated letters on a cycle) keep
    the first discovered path.
    """
    coords, letters, adj, adj_mask = _build_grid_graph(grid)
    grid_counts = Counter(letters)
    trie = _build_trie(dictionary, target_lengths, grid_counts)

    max_len = max(target_lengths)
    # mask_map[length][mask] = {word: path_tuple}
    mask_map: Dict[int, Dict[int, Dict[str, Tuple[int, ...]]]] = {
        length: {} for length in target_lengths
    }

    if not trie:
        return coords, adj_mask, {length: {} for length in target_lengths}

    def dfs(
        idx: int,
        depth: int,
        mask: int,
        node: Dict[str, object],
        path: List[int],
    ) -> None:
        if depth in target_lengths:
            word = node.get(_TRIE_END)
            if isinstance(word, str):
                by_mask = mask_map[depth].setdefault(mask, {})
                if word not in by_mask:
                    by_mask[word] = tuple(path)
        if depth == max_len:
            return
        for nidx in adj[idx]:
            bit = 1 << nidx
            if mask & bit:
                continue
            nxt = node.get(letters[nidx])
            if nxt is None:
                continue
            path.append(nidx)
            dfs(nidx, depth + 1, mask | bit, nxt, path)  # type: ignore[arg-type]
            path.pop()

    for start, ch in enumerate(letters):
        nxt = trie.get(ch)
        if nxt is not None:
            dfs(start, 1, 1 << start, nxt, [start])  # type: ignore[arg-type]

    placements: Dict[int, Dict[int, List[Tuple[str, Tuple[int, ...]]]]] = {}
    for length, by_mask in mask_map.items():
        placements[length] = {
            mask: sorted(word_paths.items(), key=lambda item: item[0])
            for mask, word_paths in by_mask.items()
        }

    return coords, adj_mask, placements


def _components_valid(
    uncovered: int,
    adj_mask: List[int],
    remaining_counts: List[Tuple[int, int]],
) -> bool:
    """Check every connected component of uncovered cells can be formed from remaining lengths."""
    if uncovered == 0:
        return True

    min_len = remaining_counts[0][0]
    # Compute bitmask of all sums achievable from subsets of remaining lengths.
    reachable_sums = 1
    for length, cnt in remaining_counts:
        for _ in range(cnt):
            reachable_sums |= reachable_sums << length

    rem = uncovered
    while rem:
        start_bit = rem & -rem
        comp = start_bit
        frontier = start_bit
        while frontier:
            nxt = 0
            f = frontier
            while f:
                b = f & -f
                idx = b.bit_length() - 1
                f ^= b
                nxt |= adj_mask[idx]
            frontier = nxt & rem & ~comp
            comp |= frontier
        rem ^= comp
        size = _popcount(comp)
        if size < min_len or not ((reachable_sums >> size) & 1):
            return False

    return True


def solve(
    grid: Grid,
    lengths: Sequence[int],
    dictionary: Iterable[str],
    max_solutions: int = 1,
) -> List[Solution]:
    """Solve a LinkedIn Wend puzzle and return up to `max_solutions` solutions."""
    validate_puzzle(grid, lengths)
    if max_solutions <= 0:
        return []

    target_counts = Counter(lengths)
    target_lengths = set(target_counts.keys())
    coords, adj_mask, placements = _enumerate_placements(grid, target_lengths, dictionary)

    # Check every required length has enough candidate masks.
    if any(len(placements[length]) == 0 for length in target_lengths):
        return []

    m = len(coords)
    all_cells = (1 << m) - 1
    sorted_lengths = sorted(target_lengths)
    masks_by_len: Dict[int, List[int]] = {
        length: sorted(placements[length].keys()) for length in sorted_lengths
    }

    solutions: List[Solution] = []

    def emit_solutions(chosen: List[Tuple[int, int]]) -> None:
        """Expand word choices for the chosen (length, mask) partition."""
        ordered = sorted(chosen, key=lambda pair: (pair[1] & -pair[1]))
        options = [placements[length][mask] for length, mask in ordered]

        acc: List[PlacedWord] = []

        def expand(pos: int) -> None:
            if len(solutions) >= max_solutions:
                return
            if pos == len(options):
                solutions.append(list(acc))
                return
            for word, path_indices in options[pos]:
                acc.append((word, [coords[i] for i in path_indices]))
                expand(pos + 1)
                acc.pop()
                if len(solutions) >= max_solutions:
                    return

        expand(0)

    def backtrack(
        used: int,
        rem_counts: Dict[int, int],
        cands: Dict[int, List[int]],
        chosen: List[Tuple[int, int]],
    ) -> None:
        if len(solutions) >= max_solutions:
            return

        uncovered = all_cells & ~used
        if uncovered == 0:
            emit_solutions(chosen)
            return

        active_lens = [(length, cnt) for length, cnt in rem_counts.items() if cnt > 0]
        # Prune if any needed length has fewer candidate masks than required count.
        for length, cnt in active_lens:
            if len(cands[length]) < cnt:
                return

        if not _components_valid(uncovered, adj_mask, active_lens):
            return

        # Compute per-cell covering counts and pick MRV uncovered cell.
        # Because every valid tiling covers the chosen cell with a unique (length, mask),
        # branching on it partitions the solution space with zero duplicate tilings.
        cell_cover: Dict[int, List[Tuple[int, int]]] = {}
        union_mask = 0
        bits = uncovered
        while bits:
            lsb = bits & -bits
            cell_cover[lsb.bit_length() - 1] = []
            bits ^= lsb

        for length, _ in active_lens:
            for mask in cands[length]:
                union_mask |= mask
                mb = mask
                while mb:
                    lsb = mb & -mb
                    cell_cover[lsb.bit_length() - 1].append((length, mask))
                    mb ^= lsb

        if union_mask != uncovered:
            return

        # Select the uncovered cell with the fewest covering placements (MRV).
        # Also detect any length with fewer disjoint choices? Check length-MRV if smaller.
        best_cell = min(cell_cover.keys(), key=lambda c: len(cell_cover[c]))
        cell_options = cell_cover[best_cell]
        if not cell_options:
            return

        branch_options = cell_options

        for length, mask in branch_options:
            if len(solutions) >= max_solutions:
                return
            next_used = used | mask
            next_rem = dict(rem_counts)
            next_rem[length] -= 1
            next_cands: Dict[int, List[int]] = {}
            possible = True
            for other_len, other_cnt in next_rem.items():
                if other_cnt <= 0:
                    continue
                filtered = [m2 for m2 in cands[other_len] if (m2 & mask) == 0]
                if len(filtered) < other_cnt:
                    possible = False
                    break
                next_cands[other_len] = filtered
            if not possible:
                continue
            chosen.append((length, mask))
            backtrack(next_used, next_rem, next_cands, chosen)
            chosen.pop()

    initial_counts = {length: target_counts[length] for length in sorted_lengths}
    backtrack(0, initial_counts, masks_by_len, [])
    return solutions


def verify_solution(
    grid: Grid,
    lengths: Sequence[int],
    solution: Solution,
    dictionary: Optional[Iterable[str]] = None,
) -> bool:
    """Independently verify that a solution satisfies all LinkedIn Wend rules."""
    try:
        validate_puzzle(grid, lengths)
    except ValueError:
        return False

    rows = len(grid)
    cols = len(grid[0])
    dict_set: Optional[Set[str]] = None
    if dictionary is not None:
        dict_set = {w.strip().upper() for w in dictionary if w.strip()}

    if len(solution) != len(lengths):
        return False

    found_lengths: List[int] = []
    covered: Set[Coord] = set()

    for word, path in solution:
        if not word or not (word.isascii() and word.isalpha()):
            return False
        norm_word = word.upper()
        if dict_set is not None and norm_word not in dict_set:
            return False
        if len(path) != len(norm_word):
            return False
        found_lengths.append(len(norm_word))

        seen_in_word: Set[Coord] = set()
        for i, (r, c) in enumerate(path):
            if not (0 <= r < rows and 0 <= c < cols):
                return False
            cell = grid[r][c]
            if cell is None:
                return False
            if cell != norm_word[i]:
                return False
            if (r, c) in seen_in_word:
                return False
            seen_in_word.add((r, c))
            if i > 0:
                pr, pc = path[i - 1]
                if abs(r - pr) + abs(c - pc) != 1:
                    return False
            if (r, c) in covered:
                return False
            covered.add((r, c))

    if Counter(found_lengths) != Counter(lengths):
        return False

    active_cells = {
        (r, c)
        for r in range(rows)
        for c in range(cols)
        if grid[r][c] is not None
    }
    return covered == active_cells


def _format_path(path: Sequence[Coord], one_indexed: bool = True) -> str:
    offset = 1 if one_indexed else 0
    return " -> ".join(f"({r + offset}, {c + offset})" for r, c in path)


def format_words(solution: Solution, one_indexed: bool = True) -> str:
    """Format the solution as a list of words with their path coordinates."""
    lines = []
    for idx, (word, path) in enumerate(solution, start=1):
        lines.append(f"{idx}. {word} ({len(word)}): {_format_path(path, one_indexed)}")
    return "\n".join(lines)


def format_board(grid: Grid, solution: Solution, one_indexed: bool = True) -> str:
    """Render the solved board labeled by word index + letter, plus word list."""
    rows = len(grid)
    cols = len(grid[0])
    num_words = len(solution)
    idx_width = len(str(num_words))

    cell_labels: Dict[Coord, str] = {}
    for w_idx, (word, path) in enumerate(solution, start=1):
        tag = str(w_idx).rjust(idx_width)
        for ch, coord in zip(word, path):
            cell_labels[coord] = f"{tag}{ch}"

    wall_label = "#" * (idx_width + 1)
    board_lines: List[str] = []
    for r in range(rows):
        row_tokens = []
        for c in range(cols):
            if grid[r][c] is None:
                row_tokens.append(wall_label)
            else:
                row_tokens.append(cell_labels.get((r, c), "?" * (idx_width + 1)))
        board_lines.append("  ".join(row_tokens))

    coord_label = "1-indexed" if one_indexed else "0-indexed"
    return (
        "\n".join(board_lines)
        + f"\n\nWords ({coord_label}):\n"
        + format_words(solution, one_indexed=one_indexed)
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Wend puzzle from a file or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a puzzle text/JSON file. Reads from stdin if omitted.",
    )
    parser.add_argument(
        "--lengths",
        help="Target word lengths (comma- or space-separated, e.g. '3,4,5,6').",
    )
    parser.add_argument(
        "--dict",
        dest="dict_path",
        default=None,
        help=f"Path to a word list file (default: {DEFAULT_DICT_PATH}).",
    )
    parser.add_argument(
        "--words",
        help="Comma-separated candidate word list (overrides --dict).",
    )
    parser.add_argument(
        "--format",
        choices=("board", "words", "json"),
        default="board",
        help="Output format (default: board).",
    )
    parser.add_argument(
        "--zero-indexed",
        action="store_true",
        help="Use 0-indexed coordinates instead of 1-indexed.",
    )
    parser.add_argument(
        "--max-solutions",
        type=int,
        default=None,
        help="Maximum number of solutions to find and print (default: 1).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="find_all",
        help="Find and print multiple solutions (up to 20).",
    )
    args = parser.parse_args(argv)

    if args.file:
        try:
            text = Path(args.file).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"Error: Could not read '{args.file}': {exc}", file=sys.stderr)
            return 2
    else:
        text = sys.stdin.read()

    lengths_override: Optional[List[int]] = None
    try:
        if args.lengths is not None:
            lengths_override = parse_lengths(args.lengths)
        grid, lengths = parse_puzzle(text, lengths_override=lengths_override)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.max_solutions is not None and args.max_solutions <= 0:
        print("Error: --max-solutions must be a positive integer.", file=sys.stderr)
        return 2

    try:
        if args.words is not None:
            raw_words = [w for w in args.words.replace(" ", ",").split(",") if w.strip()]
            dictionary = load_dictionary(words=raw_words, lengths=set(lengths))
        else:
            dictionary = load_dictionary(path=args.dict_path, lengths=set(lengths))
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.max_solutions is not None:
        display_limit = args.max_solutions
        search_limit = display_limit
    elif args.find_all:
        display_limit = 20
        search_limit = 20
    else:
        display_limit = 1
        search_limit = 2  # Probe for a second solution to note non-uniqueness

    solutions = solve(grid, lengths, dictionary, max_solutions=search_limit)

    if not solutions:
        print("No solution found.", file=sys.stderr)
        return 1

    one_indexed = not args.zero_indexed
    offset = 1 if one_indexed else 0

    if args.format == "json":
        to_emit = solutions[:display_limit]
        payload = {
            "rows": len(grid),
            "cols": len(grid[0]),
            "lengths": lengths,
            "dict_size": len(dictionary),
            "unique": len(solutions) == 1 if search_limit > 1 else None,
            "solutions": [
                [
                    {
                        "word": word,
                        "length": len(word),
                        "path": [[r + offset, c + offset] for r, c in path],
                    }
                    for word, path in sol
                ]
                for sol in to_emit
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    to_show = solutions[:display_limit]
    for i, sol in enumerate(to_show, start=1):
        if len(to_show) > 1:
            print(f"--- Solution {i} ---")
        if args.format == "words":
            print(format_words(sol, one_indexed=one_indexed))
        else:
            print(format_board(grid, sol, one_indexed=one_indexed))
        if i < len(to_show):
            print()

    if args.max_solutions is None and not args.find_all and len(solutions) > 1:
        hint = (
            " (you can also pass --dict with a smaller common-word list)"
            if args.words is None and args.dict_path is None
            else ""
        )
        print(
            f"\nNote: Multiple valid solutions exist (run with --all to inspect){hint}.",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
