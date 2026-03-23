import base64
import io
from typing import Tuple, Optional
from PIL import Image
import numpy as np

from app.config import get_settings


def decode_base64_image(base64_string: str) -> Image.Image:
    """Decode a base64 string to a PIL Image."""
    if "," in base64_string:
        base64_string = base64_string.split(",")[1]
    
    image_bytes = base64.b64decode(base64_string)
    image = Image.open(io.BytesIO(image_bytes))
    
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[3])
        image = background
    elif image.mode != "RGB":
        image = image.convert("RGB")
    
    return image


def encode_image_to_base64(image: Image.Image, format: str = "PNG") -> str:
    """Encode a PIL Image to a base64 string."""
    buffer = io.BytesIO()
    image.save(buffer, format=format)
    buffer.seek(0)
    base64_string = base64.b64encode(buffer.read()).decode("utf-8")
    return f"data:image/{format.lower()};base64,{base64_string}"


def pad_image_to_square(
    image: Image.Image,
    target_size: Optional[int] = None,
    padding_color: str = "black"
) -> Tuple[Image.Image, dict]:
    """
    Pad an image to a square with the specified target size.
    
    Returns the padded image and metadata about the original dimensions
    and padding offsets for later cropping.
    """
    settings = get_settings()
    target_size = target_size or settings.target_image_size
    
    original_width, original_height = image.size
    
    scale = min(target_size / original_width, target_size / original_height)
    
    new_width = int(original_width * scale)
    new_height = int(original_height * scale)
    
    resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    color_map = {
        "black": (0, 0, 0),
        "white": (255, 255, 255),
        "gray": (128, 128, 128),
    }
    fill_color = color_map.get(padding_color, (0, 0, 0))
    
    padded_image = Image.new("RGB", (target_size, target_size), fill_color)
    
    offset_x = (target_size - new_width) // 2
    offset_y = (target_size - new_height) // 2
    
    padded_image.paste(resized_image, (offset_x, offset_y))
    
    metadata = {
        "original_width": original_width,
        "original_height": original_height,
        "scaled_width": new_width,
        "scaled_height": new_height,
        "offset_x": offset_x,
        "offset_y": offset_y,
        "target_size": target_size,
        "scale": scale,
    }
    
    return padded_image, metadata


def unpad_image(
    padded_image: Image.Image,
    metadata: dict
) -> Image.Image:
    """
    Remove padding from an image and restore it to the original aspect ratio.
    """
    offset_x = metadata["offset_x"]
    offset_y = metadata["offset_y"]
    scaled_width = metadata["scaled_width"]
    scaled_height = metadata["scaled_height"]
    original_width = metadata["original_width"]
    original_height = metadata["original_height"]
    
    cropped = padded_image.crop((
        offset_x,
        offset_y,
        offset_x + scaled_width,
        offset_y + scaled_height
    ))
    
    restored = cropped.resize(
        (original_width, original_height),
        Image.Resampling.LANCZOS
    )
    
    return restored


def create_colored_mask_overlay(
    mask: Image.Image,
    color: Tuple[int, int, int] = (99, 102, 241),
    alpha: int = 128
) -> Image.Image:
    """
    Create a colored overlay from a binary mask for visualization.
    
    Args:
        mask: Binary mask (white = selected area)
        color: RGB color tuple for the overlay
        alpha: Transparency level (0-255)
    
    Returns:
        RGBA image with the colored mask
    """
    if mask.mode != "L":
        mask = mask.convert("L")
    
    mask_np = np.array(mask)
    
    overlay = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    overlay_np = np.array(overlay)
    
    overlay_np[mask_np > 127] = (*color, alpha)
    
    return Image.fromarray(overlay_np)


def composite_mask_on_image(
    image: Image.Image,
    mask: Image.Image,
    color: Tuple[int, int, int] = (99, 102, 241),
    alpha: int = 128
) -> Image.Image:
    """
    Composite a colored mask overlay on top of an image.
    """
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    
    overlay = create_colored_mask_overlay(mask, color, alpha)
    
    if overlay.size != image.size:
        overlay = overlay.resize(image.size, Image.Resampling.NEAREST)
    
    result = Image.alpha_composite(image, overlay)
    
    return result.convert("RGB")
