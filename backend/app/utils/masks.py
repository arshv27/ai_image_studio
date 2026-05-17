"""Mask encoding/decoding and conversion helpers."""
from __future__ import annotations

import base64
import io

import numpy as np
from PIL import Image


def encode_mask(mask: np.ndarray | Image.Image) -> str:
    """Encode a binary mask (0/255 grayscale) as a PNG data URL."""
    if isinstance(mask, np.ndarray):
        if mask.dtype != np.uint8:
            mask = (mask > 0).astype(np.uint8) * 255
        mask = Image.fromarray(mask, mode="L")
    elif mask.mode != "L":
        mask = mask.convert("L")
    buf = io.BytesIO()
    mask.save(buf, format="PNG")
    return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"


def decode_mask(data: str) -> Image.Image:
    if "," in data and data.startswith("data:"):
        data = data.split(",", 1)[1]
    raw = base64.b64decode(data)
    image = Image.open(io.BytesIO(raw))
    image.load()
    return image.convert("L")


def binarize(mask: Image.Image, threshold: int = 127) -> np.ndarray:
    return (np.array(mask.convert("L")) > threshold).astype(np.uint8) * 255


def bounds_of(mask: np.ndarray) -> dict | None:
    """Return tight bounding box of nonzero pixels, or None if mask is empty."""
    binary = mask > 127
    rows = np.any(binary, axis=1)
    cols = np.any(binary, axis=0)
    if not rows.any() or not cols.any():
        return None
    y0, y1 = np.where(rows)[0][[0, -1]]
    x0, x1 = np.where(cols)[0][[0, -1]]
    return {
        "x": int(x0),
        "y": int(y0),
        "width": int(x1 - x0 + 1),
        "height": int(y1 - y0 + 1),
    }


def colored_overlay(
    mask: Image.Image | np.ndarray,
    color: tuple[int, int, int] = (99, 102, 241),
    alpha: int = 140,
) -> Image.Image:
    """RGBA overlay of a binary mask for canvas display."""
    if isinstance(mask, Image.Image):
        mask = np.array(mask.convert("L"))
    h, w = mask.shape
    overlay = np.zeros((h, w, 4), dtype=np.uint8)
    sel = mask > 127
    overlay[sel] = (*color, alpha)
    return Image.fromarray(overlay, mode="RGBA")


def union(a: np.ndarray | None, b: np.ndarray) -> np.ndarray:
    if a is None:
        return b
    return np.maximum(a, b)


def difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Remove `b` from `a` (used for negative refinement strokes)."""
    out = a.copy()
    out[b > 127] = 0
    return out
