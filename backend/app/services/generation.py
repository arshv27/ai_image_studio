"""Text-to-image generation via Hugging Face FLUX.1-schnell."""
from __future__ import annotations

import asyncio
import logging

from PIL import Image, ImageDraw, ImageFont

from app.config import get_settings

log = logging.getLogger(__name__)


class GenerationService:
    def __init__(self) -> None:
        s = get_settings()
        self._client = None
        if s.hf_api_key:
            try:
                from huggingface_hub import InferenceClient

                self._client = InferenceClient(api_key=s.hf_api_key)
                log.info("Hugging Face FLUX ready")
            except Exception as exc:
                log.warning("HF init failed: %s", exc)

    async def generate(
        self,
        prompt: str,
        negative_prompt: str | None = None,
        width: int = 1024,
        height: int = 1024,
    ) -> Image.Image:
        if self._client is None:
            return self._placeholder(prompt, width, height)

        s = get_settings()
        loop = asyncio.get_event_loop()
        log.info("FLUX generating: %.60s …", prompt)
        image = await loop.run_in_executor(
            None,
            lambda: self._client.text_to_image(
                prompt=prompt,
                model=s.flux_model,
                width=width,
                height=height,
            ),
        )
        if image.mode != "RGB":
            image = image.convert("RGB")
        return image

    def _placeholder(self, prompt: str, w: int, h: int) -> Image.Image:
        image = Image.new("RGB", (w, h), (24, 24, 32))
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
        except Exception:
            font = ImageFont.load_default()
        draw.rectangle([(20, 20), (w - 20, h - 20)], outline=(60, 60, 100), width=2)
        draw.text(
            (w // 2, h // 2 - 20),
            "Configure HF_API_KEY to enable generation",
            fill=(160, 170, 200),
            anchor="mm",
            font=font,
        )
        draw.text(
            (w // 2, h // 2 + 20),
            f'"{prompt[:80]}…"' if len(prompt) > 80 else f'"{prompt}"',
            fill=(120, 120, 140),
            anchor="mm",
            font=font,
        )
        return image


generation_service = GenerationService()
