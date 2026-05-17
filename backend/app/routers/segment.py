"""Segmentation endpoints (point / box / text → SAM)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.segmentation import Box, Point, segmentation_service
from app.storage import get_store
from app.utils.masks import bounds_of, colored_overlay, encode_mask

log = logging.getLogger(__name__)
router = APIRouter()


class PointIn(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    positive: bool = True


class BoxIn(BaseModel):
    x0: float = Field(ge=0.0, le=1.0)
    y0: float = Field(ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)


class SegmentRequest(BaseModel):
    asset_id: str
    points: list[PointIn] = []
    box: BoxIn | None = None
    target: str | None = None  # "the cat", etc — Gemini will locate it


class SegmentResponse(BaseModel):
    mask: str         # data URL — binary mask (white = selected)
    overlay: str      # data URL — colored RGBA overlay for canvas display
    bounds: dict | None
    width: int
    height: int


@router.post("/api/segment", response_model=SegmentResponse)
async def segment(req: SegmentRequest):
    store = get_store()
    if not store.exists(req.asset_id):
        raise HTTPException(status_code=404, detail="asset not found")
    image = store.load(req.asset_id)

    points = [Point(p.x, p.y, p.positive) for p in req.points]
    box: Box | None = Box(req.box.x0, req.box.y0, req.box.x1, req.box.y1) if req.box else None

    if not points and box is None:
        if not req.target:
            raise HTTPException(
                status_code=400,
                detail="provide at least one of: points, box, target",
            )
        located = await segmentation_service.locate_with_text(image, req.target)
        if located is None:
            raise HTTPException(
                status_code=404, detail=f"could not find {req.target!r}"
            )
        box = located

    try:
        mask = await segmentation_service.segment(image, points=points, box=box)
    except Exception as exc:
        log.exception("segmentation failed")
        raise HTTPException(status_code=500, detail=f"segmentation failed: {exc}")

    return SegmentResponse(
        mask=encode_mask(mask),
        overlay=encode_mask(colored_overlay(mask)),
        bounds=bounds_of(mask),
        width=image.width,
        height=image.height,
    )
