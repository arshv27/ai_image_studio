"""Segmentation via MobileSAM (point + box prompts).

Refinement is done client-side: the frontend keeps the current set of positive
and negative points and re-calls `/api/segment` to get an updated mask. The
service itself is stateless.
"""
from __future__ import annotations

import asyncio
import logging
import tempfile
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from app.config import get_settings

log = logging.getLogger(__name__)


@dataclass
class Point:
    x: float  # 0..1
    y: float  # 0..1
    positive: bool = True


@dataclass
class Box:
    x0: float  # 0..1
    y0: float
    x1: float
    y1: float


class SegmentationService:
    def __init__(self) -> None:
        self._sam = None
        self._gemini = None
        self._sam_lock = asyncio.Lock()
        self._init_sam()
        self._init_gemini()

    def _init_sam(self) -> None:
        s = get_settings()
        try:
            from ultralytics import SAM

            self._sam = SAM(s.sam_weights)
            log.info("MobileSAM loaded (%s)", s.sam_weights)
        except Exception as exc:
            log.warning("MobileSAM unavailable: %s", exc)

    def _init_gemini(self) -> None:
        s = get_settings()
        if not s.gemini_api_key:
            return
        try:
            import google.generativeai as genai

            genai.configure(api_key=s.gemini_api_key)
            self._gemini = genai.GenerativeModel("gemini-2.5-flash")
            log.info("Gemini vision ready for text→box")
        except Exception as exc:
            log.warning("Gemini vision unavailable: %s", exc)

    async def segment(
        self,
        image: Image.Image,
        points: list[Point] | None = None,
        box: Box | None = None,
    ) -> np.ndarray:
        """Run SAM with the given prompts. Returns an HxW uint8 mask (0/255)."""
        if self._sam is None:
            return self._fallback_mask(image, points, box)

        w, h = image.size
        sam_points = []
        sam_labels = []
        for p in points or []:
            sam_points.append([int(p.x * w), int(p.y * h)])
            sam_labels.append(1 if p.positive else 0)

        sam_box = None
        if box is not None:
            sam_box = [
                int(box.x0 * w),
                int(box.y0 * h),
                int(box.x1 * w),
                int(box.y1 * h),
            ]

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image.save(tmp.name)
            tmp_path = Path(tmp.name)

        try:
            kwargs: dict = {"verbose": False}
            if sam_points:
                kwargs["points"] = [sam_points]
                kwargs["labels"] = [sam_labels]
            if sam_box is not None:
                kwargs["bboxes"] = [sam_box]

            async with self._sam_lock:
                loop = asyncio.get_event_loop()
                results = await loop.run_in_executor(
                    None, lambda: self._sam(str(tmp_path), **kwargs)
                )
        finally:
            with suppress(OSError):
                tmp_path.unlink()

        if not results or results[0].masks is None or len(results[0].masks.data) == 0:
            log.warning("SAM returned no masks; using fallback")
            return self._fallback_mask(image, points, box)

        masks = results[0].masks.data.cpu().numpy()  # (N, H, W)
        # Combine multiple SAM outputs (the model returns several candidates).
        combined = np.any(masks > 0.5, axis=0).astype(np.uint8) * 255

        if combined.shape != (h, w):
            mask_pil = Image.fromarray(combined, mode="L").resize(
                (w, h), Image.NEAREST
            )
            combined = np.array(mask_pil)

        coverage = (combined > 127).mean() * 100
        log.info("SAM mask: %.1f%% coverage", coverage)
        return combined

    async def locate_with_text(
        self, image: Image.Image, target: str
    ) -> Box | None:
        """Ask Gemini for a normalized bounding box around `target`."""
        if self._gemini is None:
            return None

        prompt = (
            f"Find the {target!r} in this image. Reply with JSON only:\n"
            '{"x0": <float>, "y0": <float>, "x1": <float>, "y1": <float>}\n'
            "All values normalized 0..1 (x = left→right, y = top→bottom).\n"
            'If you cannot find it, reply {"x0":-1,"y0":-1,"x1":-1,"y1":-1}.'
        )
        loop = asyncio.get_event_loop()
        try:
            response = await loop.run_in_executor(
                None,
                lambda: self._gemini.generate_content(
                    [image, prompt],
                    generation_config={
                        "temperature": 0.2,
                        "response_mime_type": "application/json",
                    },
                ),
            )
            import json

            data = json.loads(response.text)
            x0, y0, x1, y1 = (
                float(data["x0"]),
                float(data["y0"]),
                float(data["x1"]),
                float(data["y1"]),
            )
            if min(x0, y0, x1, y1) < 0 or x1 <= x0 or y1 <= y0:
                return None
            return Box(
                x0=max(0.0, min(1.0, x0)),
                y0=max(0.0, min(1.0, y0)),
                x1=max(0.0, min(1.0, x1)),
                y1=max(0.0, min(1.0, y1)),
            )
        except Exception as exc:
            log.warning("Gemini locate failed: %s", exc)
            return None

    def _fallback_mask(
        self,
        image: Image.Image,
        points: list[Point] | None,
        box: Box | None,
    ) -> np.ndarray:
        """If SAM isn't available, return a circle or rectangle so the UI still works."""
        w, h = image.size
        mask = np.zeros((h, w), dtype=np.uint8)
        if box is not None:
            x0, y0 = int(box.x0 * w), int(box.y0 * h)
            x1, y1 = int(box.x1 * w), int(box.y1 * h)
            mask[y0:y1, x0:x1] = 255
            return mask
        cx, cy = w // 2, h // 2
        if points:
            p = points[0]
            cx, cy = int(p.x * w), int(p.y * h)
        r = int(min(w, h) * 0.15)
        yy, xx = np.ogrid[:h, :w]
        mask[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r] = 255
        return mask


segmentation_service = SegmentationService()
