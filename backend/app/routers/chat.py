from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.services.llm_service import llm_service
from app.services.image_generation import image_generation_service
from app.services.inpainting import inpainting_service
from app.services.segmentation import segmentation_service


router = APIRouter()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    currentImage: Optional[str] = None
    activeMask: Optional[str] = None
    history: Optional[list[ChatMessage]] = None


class ChatResponse(BaseModel):
    message: str
    intent: str
    enhancedPrompt: Optional[str] = None
    imageUrl: Optional[str] = None
    maskUrl: Optional[str] = None
    targetObject: Optional[str] = None
    dimensions: Optional[dict] = None


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Main chat endpoint that handles all user interactions.
    Routes to appropriate services based on detected intent.
    """
    try:
        has_image = request.currentImage is not None
        has_mask = request.activeMask is not None
        
        history_dicts = None
        if request.history:
            history_dicts = [{"role": m.role, "content": m.content} for m in request.history]
        
        # Pass the image to Gemini for multimodal understanding
        intent_result = await llm_service.analyze_intent(
            user_message=request.message,
            has_current_image=has_image,
            has_active_mask=has_mask,
            chat_history=history_dicts,
            current_image_base64=request.currentImage
        )
        
        response = ChatResponse(
            message=intent_result.message,
            intent=intent_result.intent,
            enhancedPrompt=intent_result.enhanced_prompt,
            targetObject=intent_result.target_object,
        )
        
        # GENERATE: Create a new image from scratch
        if intent_result.intent == "generate" and intent_result.enhanced_prompt:
            try:
                result = await image_generation_service.generate(
                    prompt=intent_result.enhanced_prompt
                )
                response.imageUrl = result["image"]
                response.dimensions = result.get("dimensions")
                response.message = f"{intent_result.message}\n\nHere's your generated image!"
            except Exception as e:
                response.message = f"I tried to generate the image but encountered an error: {str(e)}. Please make sure the API key is configured correctly."
        
        # GLOBAL EDIT: Transform the entire image
        elif intent_result.intent == "global_edit" and has_image and intent_result.enhanced_prompt:
            try:
                result = await inpainting_service.image_to_image(
                    image=request.currentImage,
                    prompt=intent_result.enhanced_prompt
                )
                response.imageUrl = result["image"]
                response.dimensions = result.get("dimensions")
                response.message = f"{intent_result.message}\n\nI've applied the changes to your image!"
            except Exception as e:
                response.message = f"I tried to edit the image but encountered an error: {str(e)}. Please try again."
        
        # LOCAL EDIT: Edit a specific part of the image
        elif intent_result.intent == "local_edit" and has_image and intent_result.enhanced_prompt:
            mask_to_use = None
            
            # If LLM identified a target object, ALWAYS do fresh segmentation
            # This ensures each edit targets the correct object
            if intent_result.target_object:
                try:
                    print(f"🔍 Auto-segmenting: {intent_result.target_object}")
                    segment_result = await segmentation_service.segment_text(
                        image=request.currentImage,
                        target=intent_result.target_object
                    )
                    mask_to_use = segment_result.get("binaryMask", segment_result["mask"])
                    print(f"✓ Auto-segmented '{intent_result.target_object}'")
                except Exception as e:
                    print(f"⚠️ Auto-segmentation failed: {e}")
                    response.message = f"I couldn't find the {intent_result.target_object}. Please click on it in the image to select it."
                    return response
            # Only use frontend mask if no target object was identified (user clicked to select)
            elif has_mask:
                print(f"🎯 Using user-selected mask (no target object identified)")
                mask_to_use = request.activeMask
            
            # Apply inpainting
            if mask_to_use:
                try:
                    result = await inpainting_service.inpaint(
                        image=request.currentImage,
                        mask=mask_to_use,
                        prompt=intent_result.enhanced_prompt
                    )
                    response.imageUrl = result["image"]
                    response.dimensions = result.get("dimensions")
                    response.maskUrl = None  # Clear mask since edit is done
                    target_desc = f"the {intent_result.target_object}" if intent_result.target_object else "the selected area"
                    response.message = f"Done! I've updated {target_desc}."
                except Exception as e:
                    response.message = f"Edit failed: {str(e)}. Please try again."
            else:
                response.message = "Please click on what you want to edit, or describe the target object."
        
        return response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
