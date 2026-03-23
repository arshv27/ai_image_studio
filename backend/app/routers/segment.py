from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.services.segmentation import segmentation_service
from app.utils.image_processing import decode_base64_image, encode_image_to_base64


router = APIRouter()


class SegmentRequest(BaseModel):
    image: str
    clickX: float
    clickY: float


class SegmentResponse(BaseModel):
    mask: str
    bounds: dict
    message: str


@router.post("/segment", response_model=SegmentResponse)
async def segment_image(request: SegmentRequest):
    """
    Generate a segmentation mask for the clicked point using SAM.
    """
    try:
        result = await segmentation_service.segment_point(
            image=request.image,
            x=request.clickX,
            y=request.clickY
        )
        
        return SegmentResponse(
            mask=result["mask"],
            bounds=result["bounds"],
            message="Area selected successfully."
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Segmentation failed: {str(e)}")


class AutoSegmentRequest(BaseModel):
    image: str
    target: str


@router.post("/segment/auto", response_model=SegmentResponse)
async def auto_segment(request: AutoSegmentRequest):
    """
    Automatically segment a target object using text description.
    Uses Grounding DINO + SAM or similar zero-shot segmentation.
    """
    try:
        result = await segmentation_service.segment_text(
            image=request.image,
            target=request.target
        )
        
        return SegmentResponse(
            mask=result["mask"],
            bounds=result["bounds"],
            message=f"Found and selected: {request.target}"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Auto-segmentation failed: {str(e)}")
