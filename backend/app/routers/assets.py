"""Serves stored image bytes at `/assets/{id}.png` and accepts uploads."""
from __future__ import annotations

import logging

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from app.config import get_settings
from app.storage import get_store
from app.utils.images import decode_data_url, fit_within

log = logging.getLogger(__name__)
router = APIRouter()


@router.get("/assets/{asset_id}.png")
async def get_asset(asset_id: str) -> Response:
    store = get_store()
    if not store.exists(asset_id):
        raise HTTPException(status_code=404, detail="asset not found")
    data = store.load_bytes(asset_id)
    return Response(content=data, media_type="image/png")


class UploadJSON(BaseModel):
    image: str  # data URL or raw base64


@router.post("/api/upload")
async def upload(payload: UploadJSON):
    """Upload via JSON (base64). Returns the new AssetRef."""
    s = get_settings()
    try:
        image = decode_data_url(payload.image)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"invalid image: {exc}")
    image = fit_within(image, s.max_edge)
    asset = get_store().save(image)
    log.info("uploaded asset %s (%dx%d)", asset.id, asset.width, asset.height)
    return asset.to_dict()


@router.post("/api/upload/file")
async def upload_file(file: UploadFile = File(...)):
    """Upload via multipart (also supported)."""
    s = get_settings()
    data = await file.read()
    try:
        asset = get_store().save_bytes(data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"invalid image: {exc}")
    # Re-load to fit-within if needed.
    image = get_store().load(asset.id)
    fitted = fit_within(image, s.max_edge)
    if fitted is not image:
        asset = get_store().save(fitted)
    return asset.to_dict()
