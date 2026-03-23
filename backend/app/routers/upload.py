from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.utils.image_processing import (
    decode_base64_image,
    encode_image_to_base64,
    pad_image_to_square,
)
from app.config import get_settings


router = APIRouter()


class UploadRequest(BaseModel):
    image: str


class UploadResponse(BaseModel):
    imageUrl: str
    dimensions: dict
    message: str


@router.post("/upload", response_model=UploadResponse)
async def upload_image(request: UploadRequest):
    """
    Upload and preprocess an image.
    Pads the image to a square for consistent AI model processing.
    """
    try:
        settings = get_settings()
        
        original_image = decode_base64_image(request.image)
        
        padded_image, metadata = pad_image_to_square(
            original_image,
            target_size=settings.target_image_size,
            padding_color=settings.padding_color
        )
        
        processed_base64 = encode_image_to_base64(padded_image)
        
        return UploadResponse(
            imageUrl=processed_base64,
            dimensions={
                "width": settings.target_image_size,
                "height": settings.target_image_size,
                "originalWidth": metadata["original_width"],
                "originalHeight": metadata["original_height"],
                "offsetX": metadata["offset_x"],
                "offsetY": metadata["offset_y"],
                "scale": metadata["scale"],
            },
            message="Image uploaded and processed successfully."
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process image: {str(e)}")
