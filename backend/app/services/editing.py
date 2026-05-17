"""Inpainting and image-to-image transformation via fal.ai.

Two important quality improvements over the original:

1. We never letterbox. The model runs at a /8-snapped version of the actual
   aspect ratio; results are then resized back to the original size.

2. After inpainting we paste the model output back into the source image using
   a feathered version of the mask. This guarantees pixels OUTSIDE the mask
   are byte-for-byte the original — the model can never drift on regions the
   user didn't ask to change.
"""
from __future__ import annotations

import asyncio
import base64
import io
import logging

import httpx
import numpy as np
from PIL import Image

from app.config import get_settings
from app.utils.images import composite_with_mask, to_model_size

log = logging.getLogger(__name__)


class EditingService:
    def __init__(self) -> None:
        s = get_settings()
        self._fal = None
        if s.fal_key:
            try:
                import fal_client
                import os

                os.environ["FAL_KEY"] = s.fal_key
                self._fal = fal_client
                log.info("fal.ai inpainting ready")
            except Exception as exc:
                log.warning("fal.ai init failed: %s", exc)

    async def inpaint(
        self,
        image: Image.Image,
        mask: np.ndarray,
        prompt: str,
        negative_prompt: str | None = None,
    ) -> Image.Image:
        """Inpaint masked region. White=edit, black=keep. Result is composited
        back onto `image` so untouched regions are preserved exactly."""
        if self._fal is None:
            return self._placeholder_edit(image, mask, prompt)

        s = get_settings()
        # Downscale for the model, remember original size.
        model_image, original_size = to_model_size(image, target=s.inpaint_size)
        mask_pil = Image.fromarray(mask, mode="L").resize(
            model_image.size, Image.NEAREST
        )

        image_uri = _to_data_uri(model_image)
        mask_uri = _to_data_uri(mask_pil)

        log.info("fal.ai inpaint: %.60s", prompt)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: self._fal.subscribe(
                "fal-ai/inpaint",
                arguments={
                    "model_name": "diffusers/stable-diffusion-xl-1.0-inpainting-0.1",
                    "prompt": prompt,
                    "negative_prompt": negative_prompt
                    or "blurry, low quality, deformed, watermark, text",
                    "image_url": image_uri,
                    "mask_url": mask_uri,
                    "num_inference_steps": 40,
                    "guidance_scale": 8.0,
                    "image_size": {
                        "width": model_image.width,
                        "height": model_image.height,
                    },
                },
            ),
        )

        edited = await _download_image(result["image"]["url"])
        # Resize edited back to the original size, then composite using the
        # ORIGINAL-resolution mask (preserves crisp untouched pixels).
        edited = edited.resize(original_size, Image.Resampling.LANCZOS)
        original_mask = Image.fromarray(mask, mode="L")
        if original_mask.size != original_size:
            original_mask = original_mask.resize(original_size, Image.NEAREST)
        return composite_with_mask(image, edited, original_mask, feather=8)

    async def transform(
        self,
        image: Image.Image,
        prompt: str,
        strength: float = 0.6,
        negative_prompt: str | None = None,
    ) -> Image.Image:
        """Global image transformation via SDXL img2img on fal.ai."""
        if self._fal is None:
            return self._placeholder_edit(image, None, prompt, label="TRANSFORM")

        s = get_settings()
        model_image, original_size = to_model_size(image, target=s.inpaint_size)
        image_uri = _to_data_uri(model_image)

        log.info("fal.ai img2img: %.60s", prompt)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: self._fal.subscribe(
                "fal-ai/fast-sdxl/image-to-image",
                arguments={
                    "prompt": prompt,
                    "image_url": image_uri,
                    "strength": strength,
                    "negative_prompt": negative_prompt
                    or "blurry, low quality, deformed, watermark",
                    "num_inference_steps": 30,
                    "guidance_scale": 7.5,
                    "image_size": {
                        "width": model_image.width,
                        "height": model_image.height,
                    },
                },
            ),
        )
        edited = await _download_image(result["images"][0]["url"])
        return edited.resize(original_size, Image.Resampling.LANCZOS)

    def _placeholder_edit(
        self,
        image: Image.Image,
        mask: np.ndarray | None,
        prompt: str,
        label: str = "EDIT",
    ) -> Image.Image:
        from PIL import ImageDraw, ImageFont, ImageFilter

        out = image.copy().filter(ImageFilter.GaussianBlur(radius=1))
        draw = ImageDraw.Draw(out)
        try:
            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20
            )
        except Exception:
            font = ImageFont.load_default()
        w, h = out.size
        text = f"[{label} placeholder] {prompt[:50]}"
        draw.rectangle([(20, h - 60), (w - 20, h - 20)], fill=(20, 20, 30))
        draw.text((30, h - 50), text, fill=(180, 180, 200), font=font)
        return out


def _to_data_uri(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"


async def _download_image(url: str) -> Image.Image:
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url)
        resp.raise_for_status()
    img = Image.open(io.BytesIO(resp.content))
    img.load()
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


editing_service = EditingService()
