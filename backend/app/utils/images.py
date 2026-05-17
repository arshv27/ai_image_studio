"""Image utilities. No letterboxing — we preserve native aspect ratio.

The only resizing rule is: cap the longest edge so we don't ship 8K JPEGs
to inference APIs. Dimensions are also snapped to multiples of 8 (SD/SDXL
prefer this) without changing the aspect ratio.
"""
from __future__ import annotations

import base64
import io

from PIL import Image, ImageFilter


def decode_data_url(data: str) -> Image.Image:
    """Accept either a raw base64 string or a `data:image/...;base64,...` URL."""
    if "," in data and data.startswith("data:"):
        data = data.split(",", 1)[1]
    raw = base64.b64decode(data)
    image = Image.open(io.BytesIO(raw))
    image.load()
    if image.mode == "RGBA":
        bg = Image.new("RGB", image.size, (255, 255, 255))
        bg.paste(image, mask=image.split()[3])
        image = bg
    elif image.mode != "RGB":
        image = image.convert("RGB")
    return image


def encode_data_url(image: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    image.save(buf, format=fmt)
    return f"data:image/{fmt.lower()};base64,{base64.b64encode(buf.getvalue()).decode()}"


def fit_within(image: Image.Image, max_edge: int) -> Image.Image:
    """Resize so the longest edge is `max_edge`; do nothing if already smaller."""
    w, h = image.size
    longest = max(w, h)
    if longest <= max_edge:
        return image
    scale = max_edge / longest
    return image.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)


def snap_dims(width: int, height: int, multiple: int = 8) -> tuple[int, int]:
    return (
        max(multiple, (width // multiple) * multiple),
        max(multiple, (height // multiple) * multiple),
    )


def to_model_size(image: Image.Image, target: int = 1024) -> tuple[Image.Image, tuple[int, int]]:
    """Scale so the longest edge ≈ `target`, snap to /8, return (image, original_size)."""
    original = image.size
    scale = target / max(image.size)
    w = max(1, int(round(image.width * scale)))
    h = max(1, int(round(image.height * scale)))
    w, h = snap_dims(w, h)
    if (w, h) != image.size:
        image = image.resize((w, h), Image.Resampling.LANCZOS)
    return image, original


def feather_mask(mask: Image.Image, radius: int = 8) -> Image.Image:
    """Soft edges on a binary mask for clean compositing."""
    if mask.mode != "L":
        mask = mask.convert("L")
    return mask.filter(ImageFilter.GaussianBlur(radius=radius))


def composite_with_mask(
    base: Image.Image,
    overlay: Image.Image,
    mask: Image.Image,
    feather: int = 6,
) -> Image.Image:
    """Paste `overlay` onto `base` using `mask` (white=overlay, black=base)."""
    if base.size != overlay.size:
        overlay = overlay.resize(base.size, Image.Resampling.LANCZOS)
    if base.size != mask.size:
        mask = mask.resize(base.size, Image.Resampling.LANCZOS)
    soft = feather_mask(mask, radius=feather) if feather else mask.convert("L")
    return Image.composite(overlay.convert("RGB"), base.convert("RGB"), soft)
