"""Text-to-image generation endpoint."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.generation import generation_service
from app.storage import get_store

log = logging.getLogger(__name__)
router = APIRouter()


class GenerateRequest(BaseModel):
    prompt: str
    negative_prompt: str | None = None
    width: int = Field(default=1024, ge=256, le=1536)
    height: int = Field(default=1024, ge=256, le=1536)


@router.post("/api/generate")
async def generate(req: GenerateRequest):
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt is required")
    try:
        image = await generation_service.generate(
            prompt=req.prompt,
            negative_prompt=req.negative_prompt,
            width=req.width,
            height=req.height,
        )
    except Exception as exc:
        log.exception("generation failed")
        raise HTTPException(status_code=502, detail=f"generation failed: {exc}")

    asset = get_store().save(image)
    return asset.to_dict()
