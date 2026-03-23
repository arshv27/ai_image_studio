from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.services.image_generation import image_generation_service
from app.services.inpainting import inpainting_service


router = APIRouter()


class GenerateRequest(BaseModel):
    prompt: str
    negativePrompt: Optional[str] = None
    width: Optional[int] = 1024
    height: Optional[int] = 1024


class GenerateResponse(BaseModel):
    imageUrl: str
    dimensions: dict


@router.post("/generate", response_model=GenerateResponse)
async def generate_image(request: GenerateRequest):
    """
    Generate an image from a text prompt using FLUX.
    """
    try:
        result = await image_generation_service.generate(
            prompt=request.prompt,
            negative_prompt=request.negativePrompt,
            width=request.width,
            height=request.height
        )
        
        return GenerateResponse(
            imageUrl=result["image"],
            dimensions=result.get("dimensions", {
                "width": request.width,
                "height": request.height
            })
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


class InpaintRequest(BaseModel):
    image: str
    mask: str
    prompt: str
    negativePrompt: Optional[str] = None


class InpaintResponse(BaseModel):
    imageUrl: str
    dimensions: dict


@router.post("/inpaint", response_model=InpaintResponse)
async def inpaint_image(request: InpaintRequest):
    """
    Inpaint a masked region of an image with the given prompt.
    """
    try:
        result = await inpainting_service.inpaint(
            image=request.image,
            mask=request.mask,
            prompt=request.prompt,
            negative_prompt=request.negativePrompt
        )
        
        return InpaintResponse(
            imageUrl=result["image"],
            dimensions=result.get("dimensions", {})
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inpainting failed: {str(e)}")


class ImageToImageRequest(BaseModel):
    image: str
    prompt: str
    strength: Optional[float] = 0.75
    negativePrompt: Optional[str] = None


@router.post("/img2img", response_model=GenerateResponse)
async def image_to_image(request: ImageToImageRequest):
    """
    Transform an image based on a text prompt (global edit).
    """
    try:
        result = await inpainting_service.image_to_image(
            image=request.image,
            prompt=request.prompt,
            strength=request.strength,
            negative_prompt=request.negativePrompt
        )
        
        return GenerateResponse(
            imageUrl=result["image"],
            dimensions=result.get("dimensions", {})
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image-to-image failed: {str(e)}")
