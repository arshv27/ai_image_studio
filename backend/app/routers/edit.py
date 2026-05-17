"""Inpainting + image-to-image transformation endpoints."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.editing import editing_service
from app.storage import get_store
from app.utils.masks import binarize, decode_mask

log = logging.getLogger(__name__)
router = APIRouter()


class InpaintRequest(BaseModel):
    asset_id: str
    mask: str            # data URL — binary mask (white = edit)
    prompt: str
    negative_prompt: str | None = None


class TransformRequest(BaseModel):
    asset_id: str
    prompt: str
    strength: float = Field(default=0.55, ge=0.1, le=0.95)
    negative_prompt: str | None = None


@router.post("/api/inpaint")
async def inpaint(req: InpaintRequest):
    store = get_store()
    if not store.exists(req.asset_id):
        raise HTTPException(status_code=404, detail="asset not found")
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is required")

    image = store.load(req.asset_id)
    mask_pil = decode_mask(req.mask).resize(image.size)
    mask = binarize(mask_pil)
    if mask.sum() == 0:
        raise HTTPException(status_code=400, detail="mask is empty")

    try:
        edited = await editing_service.inpaint(
            image=image,
            mask=mask,
            prompt=req.prompt,
            negative_prompt=req.negative_prompt,
        )
    except Exception as exc:
        log.exception("inpaint failed")
        raise HTTPException(status_code=502, detail=f"inpaint failed: {exc}")

    asset = get_store().save(edited)
    return asset.to_dict()


@router.post("/api/transform")
async def transform(req: TransformRequest):
    store = get_store()
    if not store.exists(req.asset_id):
        raise HTTPException(status_code=404, detail="asset not found")
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is required")

    image = store.load(req.asset_id)
    try:
        edited = await editing_service.transform(
            image=image,
            prompt=req.prompt,
            strength=req.strength,
            negative_prompt=req.negative_prompt,
        )
    except Exception as exc:
        log.exception("transform failed")
        raise HTTPException(status_code=502, detail=f"transform failed: {exc}")

    asset = get_store().save(edited)
    return asset.to_dict()
