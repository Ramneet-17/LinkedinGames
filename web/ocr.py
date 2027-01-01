#!/usr/bin/env python3
"""Local, zero-storage screenshot OCR and grid reconstruction helpers.

Uses macOS's built-in Vision framework via `/usr/bin/swift` — no cloud uploads,
no third-party Python packages, and uploaded image bytes are deleted immediately
after processing.
"""

from __future__ import annotations

import base64
import io
import json
import re
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

OCR_SCRIPT = Path(__file__).resolve().parent / "ocr_vision.swift"
SWIFT_TIMEOUT_SECONDS = 45.0
MAX_IMAGE_BYTES = 8 * 1024 * 1024

Token = Dict[str, Any]

_MIME_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def decode_data_url(image_payload: str) -> Tuple[bytes, str]:
    """Decode a data URL or raw base64 image string into `(bytes, suffix)`."""
    if not isinstance(image_payload, str) or not image_payload.strip():
        raise ValueError("Please provide a screenshot image.")

    raw_b64 = image_payload.strip()
    suffix = ".png"
    if raw_b64.startswith("data:"):
        header, _, b64_part = raw_b64.partition(",")
        if not b64_part:
            raise ValueError("Invalid image data URL.")
        mime = header[5:].split(";", 1)[0].strip().lower()
        if mime not in _MIME_EXT:
            raise ValueError(f"Unsupported image format: {mime or 'unknown'}.")
        suffix = _MIME_EXT[mime]
        raw_b64 = b64_part

    try:
        data = base64.b64decode(raw_b64, validate=False)
    except Exception as exc:
        raise ValueError("Could not decode base64 image data.") from exc

    if not data:
        raise ValueError("Uploaded image is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Screenshot is too large (max 8 MB).")
    return data, suffix


def run_vision_ocr(image_bytes: bytes, suffix: str = ".png") -> List[Token]:
    """Run local macOS Vision OCR on image bytes inside a throwaway temp dir."""
    swift = shutil.which("swift")
    if not swift:
        raise FileNotFoundError(
            "Swift is required for local macOS Vision OCR, but `/usr/bin/swift` was not found."
        )
    if not OCR_SCRIPT.is_file():
        raise FileNotFoundError(f"Missing OCR helper script: {OCR_SCRIPT}")

    with tempfile.TemporaryDirectory(prefix="li_ocr_") as tmpdir:
        img_path = Path(tmpdir) / f"shot{suffix}"
        img_path.write_bytes(image_bytes)

        proc = subprocess.run(
            [swift, str(OCR_SCRIPT), str(img_path)],
            capture_output=True,
            text=True,
            timeout=SWIFT_TIMEOUT_SECONDS,
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or "").strip().splitlines()
            detail = err[-1] if err else f"exit {proc.returncode}"
            raise RuntimeError(f"Local OCR failed: {detail}")

        try:
            tokens = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Local OCR returned invalid JSON.") from exc
        if not isinstance(tokens, list):
            raise RuntimeError("Local OCR returned unexpected output.")
        return tokens


def _cluster_values(values: List[float], tolerance: float) -> List[float]:
    """Cluster 1D floats into sorted group centers."""
    if not values:
        return []
    ordered = sorted(values)
    groups: List[List[float]] = [[ordered[0]]]
    for val in ordered[1:]:
        if val - statistics.mean(groups[-1]) <= tolerance:
            groups[-1].append(val)
        else:
            groups.append([val])
    return [statistics.mean(g) for g in groups]


def _nearest_index(val: float, centers: List[float]) -> int:
    return min(range(len(centers)), key=lambda i: abs(centers[i] - val))


def _expand_token(token: Token, split_letters: bool = False) -> List[Token]:
    """Optionally split merged multi-letter tokens into per-character boxes."""
    text = token["text"].strip()
    if not split_letters or " " in text or len(text) <= 1 or not text.isalpha():
        return [token]
    n = len(text)
    left = token["x"] - token["w"] / 2.0
    step = token["w"] / n
    return [
        {
            "text": ch,
            "x": left + (i + 0.5) * step,
            "y": token["y"],
            "w": step,
            "h": token["h"],
            "confidence": token.get("confidence", 1.0),
        }
        for i, ch in enumerate(text)
    ]


def _build_grid_tokens(
    tokens: List[Token],
    split_letters: bool = False,
) -> Tuple[List[List[str]], List[float], List[float]]:
    """Arrange filtered OCR tokens into a 2D row/col grid using clustering."""
    expanded: List[Token] = []
    for tok in tokens:
        expanded.extend(_expand_token(tok, split_letters=split_letters))
    if not expanded:
        return [], [], []

    heights = [float(t["h"]) for t in expanded if t.get("h", 0) > 0]
    median_h = statistics.median(heights) if heights else 0.05
    widths = [float(t["w"]) for t in expanded if t.get("w", 0) > 0]
    median_w = statistics.median(widths) if widths else median_h

    row_tol = max(0.015, median_h * 0.65)
    col_tol = max(0.018, median_w * 0.75)

    row_centers = _cluster_values([float(t["y"]) for t in expanded], row_tol)
    col_centers = _cluster_values([float(t["x"]) for t in expanded], col_tol)

    grid: List[List[str]] = [
        ["." for _ in range(len(col_centers))] for _ in range(len(row_centers))
    ]
    for tok in expanded:
        r = _nearest_index(float(tok["y"]), row_centers)
        c = _nearest_index(float(tok["x"]), col_centers)
        val = str(tok["text"]).strip()
        if grid[r][c] == ".":
            grid[r][c] = val
    return grid, row_centers, col_centers


def _normalize_sumbreak_token(raw: str) -> Optional[str]:
    cleaned = raw.strip().replace("×", "x").replace("X", "x").replace("−", "-")
    cleaned = cleaned.replace(" ", "")
    if re.fullmatch(r"[+\-*x]\d+", cleaned):
        return cleaned
    if re.fullmatch(r"\d+", cleaned):
        return cleaned
    return None


def tokens_to_puzzle_text(game_id: str, tokens: List[Token]) -> Tuple[str, str]:
    """Convert raw OCR tokens into editable solver input text and a short hint."""
    clean_tokens = [t for t in tokens if str(t.get("text", "")).strip()]
    if not clean_tokens:
        raise ValueError("No text could be read from the screenshot. Try cropping closer to the board.")

    if game_id == "sumbreak":
        kept: List[Token] = []
        for t in clean_tokens:
            for part in str(t["text"]).split():
                norm = _normalize_sumbreak_token(part)
                if norm is not None:
                    kept.append({**t, "text": norm})
        if not kept:
            raise ValueError("No numbers or operator tiles (like +2, x2) were detected.")
        grid, _, _ = _build_grid_tokens(kept)
        text = "\n".join(" ".join(row) for row in grid)
        return text, "Review detected numbers/operators (+k, xk, -k) and blanks ('.'), then click Solve."

    if game_id == "patches":
        kept = []
        for t in clean_tokens:
            txt = str(t["text"]).strip().upper().replace(" ", "")
            m = re.fullmatch(r"(\d+)([SWTA]?)", txt)
            if m:
                num, shape = m.group(1), m.group(2)
                kept.append({**t, "text": f"{num}{shape}" if shape else f"{num}A"})
        if not kept:
            raise ValueError("No numeric clue cells were detected in the screenshot.")
        grid, _, _ = _build_grid_tokens(kept)
        text = "\n".join(" ".join(row) for row in grid)
        return (
            text,
            "Clues default to 'A' (any shape) when icons aren't text. Change to S (square), "
            "W (wide), or T (tall) if needed, and verify grid rows/columns ('.' for empty cells).",
        )

    if game_id == "wend":
        kept = []
        lengths: List[int] = []
        for t in clean_tokens:
            txt = str(t["text"]).strip()
            if re.fullmatch(r"[A-Za-z]+", txt):
                kept.append({**t, "text": txt.upper()})
            elif re.fullmatch(r"\d+", txt) and 2 <= int(txt) <= 15:
                lengths.append(int(txt))
        if not kept:
            raise ValueError("No letter tiles were detected in the screenshot.")
        grid, _, _ = _build_grid_tokens(kept, split_letters=True)
        lines = [" ".join(row) for row in grid]
        if lengths:
            lines.append("")
            lines.append("lengths: " + " ".join(str(x) for x in lengths))
        else:
            lines.append("")
            lines.append("lengths: ")
        return (
            "\n".join(lines),
            "Replace empty '.' tiles with '#' for dark wall cells, verify letters, and fill in "
            "the target word lengths before solving.",
        )

    if game_id == "mini-sudoku":
        kept = []
        for t in clean_tokens:
            for ch in str(t["text"]):
                if ch in "123456":
                    kept.append({**t, "text": ch})
        if not kept:
            raise ValueError("No digits 1–6 were detected in the screenshot.")
        grid, _, _ = _build_grid_tokens(kept)
        text = "\n".join(" ".join(row) for row in grid)
        return text, "Verify the 6×6 grid ('.' for blank cells) and click Solve."

    if game_id == "zip":
        kept = []
        for t in clean_tokens:
            txt = str(t["text"]).strip()
            if re.fullmatch(r"\d+", txt):
                kept.append({**t, "text": txt})
        if not kept:
            raise ValueError("No waypoint numbers were detected in the screenshot.")
        grid, _, _ = _build_grid_tokens(kept)
        text = "\n".join(" ".join(row) for row in grid)
        return text, "Verify waypoints/dimensions and add any 'walls:' lines (1-indexed r1 c1 r2 c2)."

    # Fallback (e.g. queens): return raw OCR lines for review
    grid, _, _ = _build_grid_tokens(clean_tokens)
    text = "\n".join(" ".join(row) for row in grid)
    return (
        text,
        "Queens depends on color regions (not text) — use Fetch & Solve for live Queens or "
        "paste region labels manually.",
    )


def preprocess_image_bytes(image_bytes: bytes, suffix: str = ".png") -> Tuple[bytes, str]:
    """Normalize screenshots in memory for sharper OCR (uses Pillow when installed)."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return image_bytes, suffix

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            ):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                img = bg
            elif img.mode != "RGB":
                img = img.convert("RGB")

            w, h = img.size
            # Upscale small crops so small single digits / operator tiles OCR reliably.
            min_side = min(w, h)
            if 0 < min_side < 700:
                scale = min(3.0, 900.0 / min_side)
                resample = getattr(Image, "Resampling", Image).LANCZOS
                img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), resample)

            img = ImageOps.autocontrast(img, cutoff=0.5)
            out = io.BytesIO()
            img.save(out, format="PNG")
            return out.getvalue(), ".png"
    except Exception:
        return image_bytes, suffix


def ocr_screenshot(
    game_id: str,
    image_payload: str,
    ocr_runner: Callable[[bytes, str], List[Token]] = run_vision_ocr,
) -> Dict[str, Any]:
    """Decode screenshot in memory, preprocess, run local OCR, and return puzzle text."""
    image_bytes, suffix = decode_data_url(image_payload)
    proc_bytes, proc_suffix = preprocess_image_bytes(image_bytes, suffix)
    tokens = ocr_runner(proc_bytes, proc_suffix)
    extracted_text, hint = tokens_to_puzzle_text(game_id, tokens)
    return {
        "extracted_text": extracted_text,
        "token_count": len(tokens),
        "hint": hint,
    }
