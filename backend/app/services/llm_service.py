import json
import base64
from typing import Optional, Literal
from pydantic import BaseModel

from app.config import get_settings


class IntentAnalysis(BaseModel):
    """Result of analyzing user intent."""
    intent: Literal["generate", "global_edit", "local_edit", "chat"]
    raw_prompt: str
    enhanced_prompt: Optional[str] = None
    target_object: Optional[str] = None
    message: str
    image_description: Optional[str] = None


SYSTEM_PROMPT = """You are an AI assistant for an image generation and editing studio. Your job is to:

1. ANALYZE the user's intent to determine what they want to do:
   - "generate": Create a new image from scratch (e.g., "draw a cat", "create a sunset scene")
   - "global_edit": Modify the entire existing image (e.g., "make it more vibrant", "convert to watercolor style")
   - "local_edit": Modify a specific part of an existing image (e.g., "change the car to red", "remove the background")
   - "chat": General conversation, questions, or clarification needed

2. ENHANCE prompts for image generation/editing:
   - Transform simple prompts into detailed, high-quality descriptions
   - Add artistic details: lighting, composition, style, mood, quality modifiers
   - Keep the user's core intent but make it more descriptive for AI image models
   - Use terms like: "highly detailed", "professional quality", "8k resolution", "cinematic lighting", etc.

3. For LOCAL EDITS (editing a specific object):
   - enhanced_prompt should describe what will fill the masked area
   - Be DESCRIPTIVE but focused on the target object only
   - Include: the object, the change, texture/material details, lighting consistency
   - For "make the bear green": "a green bear with vibrant emerald fur, detailed fur texture, soft natural lighting, photorealistic"
   - For "add sunglasses to the person": "person wearing stylish black aviator sunglasses, reflective lenses, high quality"
   - For "change the car to red": "a red sports car with glossy metallic paint, chrome details, same perspective, photorealistic"
   - Quality matters: include terms like "detailed", "high quality", "photorealistic" for better results

4. For GLOBAL EDITS (entire image transformation):
   - enhanced_prompt should describe the COMPLETE FINAL IMAGE with the change applied
   - Include ALL elements from the original image with the requested modification
   - This applies to style changes, color grading, etc. that affect the whole image

5. For LOCAL EDITS, also identify the TARGET OBJECT the user wants to modify.

6. If you can see the current image, describe what you observe to understand the full context.

ALWAYS respond with valid JSON in this exact format:
{
    "intent": "generate" | "global_edit" | "local_edit" | "chat",
    "raw_prompt": "the user's original prompt",
    "enhanced_prompt": "description (for local_edit: just the replacement content; for others: full scene)",
    "target_object": "the object to edit (only for local_edit, otherwise null)",
    "message": "your friendly response to the user explaining what you're doing",
    "image_description": "brief description of what you see in the current image (null if no image)"
}

Examples:

User: "a cool cyberpunk car"
Response: {
    "intent": "generate",
    "raw_prompt": "a cool cyberpunk car",
    "enhanced_prompt": "A sleek futuristic cyberpunk sports car with neon underglow lighting, chrome and matte black finish, holographic displays, parked on a rain-slicked street at night with neon signs reflecting on wet asphalt, cinematic composition, highly detailed, 8k resolution, volumetric lighting, blade runner aesthetic",
    "target_object": null,
    "message": "I'll create a stunning cyberpunk car for you! I've enhanced your prompt to include atmospheric lighting and details that will make the image really pop.",
    "image_description": null
}

User: "make the bear green" (when image shows a blue bear chasing a leopard in snow)
Response: {
    "intent": "local_edit",
    "raw_prompt": "make the bear green",
    "enhanced_prompt": "a green bear with vibrant emerald fur, detailed fur texture, dynamic pose, soft natural lighting, photorealistic, high quality",
    "target_object": "bear",
    "message": "I can see a blue bear chasing a leopard in the snow. I'll change the bear's color to green!",
    "image_description": "A blue bear chasing a leopard through a snowy landscape"
}

User: "add a hat to the cat" (when image shows a cat sitting on a couch)
Response: {
    "intent": "local_edit",
    "raw_prompt": "add a hat to the cat",
    "enhanced_prompt": "a cute cat wearing a stylish black top hat, detailed fur texture, same pose, high quality, photorealistic",
    "target_object": "cat",
    "message": "I see your cat on the couch. I'll add a stylish hat to it!",
    "image_description": "A cat sitting on a couch"
}

User: "make it look more dramatic" (when image shows a sunset)
Response: {
    "intent": "global_edit",
    "raw_prompt": "make it look more dramatic",
    "enhanced_prompt": "A breathtaking sunset with dramatically intense orange, red, and purple colors, deep shadows and bright highlights, rays of light piercing through clouds, silhouetted landscape, high contrast, cinematic color grading, professional photography, 8k resolution",
    "target_object": null,
    "message": "I'll recreate your sunset with much more dramatic lighting and intense colors!",
    "image_description": "A sunset scene"
}

User: "what can you do?"
Response: {
    "intent": "chat",
    "raw_prompt": "what can you do?",
    "enhanced_prompt": null,
    "target_object": null,
    "message": "I can help you create and edit images! You can:\\n- Describe any image and I'll generate it for you\\n- Upload an image and tell me what changes you'd like\\n- Ask me to change specific objects like 'make the car red'\\n\\nTry saying something like 'create a sunset over mountains' to get started!",
    "image_description": null
}

Remember: ALWAYS output valid JSON. For LOCAL edits, keep enhanced_prompt SHORT and focused on just the object being changed."""


class LLMService:
    """
    Service for LLM-based intent routing and prompt enhancement.
    Uses Gemini 2.5 Flash as primary and Groq Llama 3.3 70B as fallback.
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.gemini_client = None
        self.groq_client = None
        
        # Initialize Gemini 2.5 Flash (primary)
        if self.settings.gemini_api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.settings.gemini_api_key)
                self.gemini_client = genai.GenerativeModel(
                    model_name="gemini-2.5-flash",
                    generation_config={
                        "temperature": 0.7,
                        "top_p": 0.95,
                        "top_k": 40,
                        "max_output_tokens": 1024,
                        "response_mime_type": "application/json",
                    }
                )
                print("✓ Gemini 2.5 Flash initialized (primary LLM)")
            except Exception as e:
                print(f"✗ Gemini initialization failed: {e}")
        
        # Initialize Groq Llama 3.3 70B (fallback)
        if self.settings.groq_api_key:
            try:
                from groq import AsyncGroq
                self.groq_client = AsyncGroq(api_key=self.settings.groq_api_key)
                print("✓ Groq Llama 3.3 70B initialized (fallback LLM)")
            except Exception as e:
                print(f"✗ Groq initialization failed: {e}")
    
    async def analyze_intent(
        self,
        user_message: str,
        has_current_image: bool = False,
        has_active_mask: bool = False,
        chat_history: Optional[list] = None,
        current_image_base64: Optional[str] = None
    ) -> IntentAnalysis:
        """Analyze user intent and enhance the prompt if needed."""
        
        # Try Gemini first (supports multimodal)
        if self.gemini_client:
            try:
                result = await self._analyze_with_gemini(
                    user_message=user_message,
                    has_current_image=has_current_image,
                    has_active_mask=has_active_mask,
                    chat_history=chat_history,
                    current_image_base64=current_image_base64
                )
                if result:
                    return result
            except Exception as e:
                print(f"Gemini API error: {e}, falling back to Groq")
        
        # Fallback to Groq
        if self.groq_client:
            try:
                result = await self._analyze_with_groq(
                    user_message=user_message,
                    has_current_image=has_current_image,
                    has_active_mask=has_active_mask,
                    chat_history=chat_history
                )
                if result:
                    return result
            except Exception as e:
                print(f"Groq API error: {e}, using keyword fallback")
        
        # Final fallback: keyword-based analysis
        return self._fallback_analysis(user_message, has_current_image)
    
    async def _analyze_with_gemini(
        self,
        user_message: str,
        has_current_image: bool,
        has_active_mask: bool,
        chat_history: Optional[list],
        current_image_base64: Optional[str]
    ) -> Optional[IntentAnalysis]:
        """Use Gemini for intent analysis with optional image understanding."""
        import asyncio
        
        context = ""
        if has_current_image:
            context += "The user currently has an image loaded on the canvas. "
        if has_active_mask:
            context += "The user has selected a specific area of the image. "
        
        full_prompt = f"{SYSTEM_PROMPT}\n\n"
        
        if chat_history:
            full_prompt += "Recent conversation:\n"
            for msg in chat_history[-6:]:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                full_prompt += f"{role}: {content}\n"
            full_prompt += "\n"
        
        full_prompt += f"{context}\nUser message: {user_message}"
        
        parts = []
        
        # Add image if available (Gemini multimodal feature)
        if current_image_base64 and has_current_image:
            try:
                if "," in current_image_base64:
                    image_data = current_image_base64.split(",")[1]
                else:
                    image_data = current_image_base64
                
                image_bytes = base64.b64decode(image_data)
                parts.append({
                    "mime_type": "image/png",
                    "data": image_bytes
                })
                full_prompt += "\n\n[The current image is attached above. Please analyze it to provide context-aware responses.]"
            except Exception as e:
                print(f"Could not process image for Gemini: {e}")
        
        parts.append(full_prompt)
        
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.gemini_client.generate_content(parts)
        )
        
        content = response.text
        result = json.loads(content)
        
        return IntentAnalysis(
            intent=result.get("intent", "chat"),
            raw_prompt=result.get("raw_prompt", user_message),
            enhanced_prompt=result.get("enhanced_prompt"),
            target_object=result.get("target_object"),
            message=result.get("message", "I understand. Let me help you with that."),
            image_description=result.get("image_description")
        )
    
    async def _analyze_with_groq(
        self,
        user_message: str,
        has_current_image: bool,
        has_active_mask: bool,
        chat_history: Optional[list]
    ) -> Optional[IntentAnalysis]:
        """Use Groq Llama 3.3 70B for intent analysis (text-only, very fast)."""
        
        context = ""
        if has_current_image:
            context += "The user currently has an image loaded on the canvas. "
        if has_active_mask:
            context += "The user has selected a specific area of the image. "
        
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
        ]
        
        if chat_history:
            for msg in chat_history[-6:]:
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })
        
        full_message = f"{context}\nUser message: {user_message}" if context else user_message
        messages.append({"role": "user", "content": full_message})
        
        response = await self.groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
        
        content = response.choices[0].message.content
        result = json.loads(content)
        
        return IntentAnalysis(
            intent=result.get("intent", "chat"),
            raw_prompt=result.get("raw_prompt", user_message),
            enhanced_prompt=result.get("enhanced_prompt"),
            target_object=result.get("target_object"),
            message=result.get("message", "I understand. Let me help you with that."),
            image_description=result.get("image_description")
        )
    
    def _fallback_analysis(
        self,
        user_message: str,
        has_current_image: bool
    ) -> IntentAnalysis:
        """Fallback intent analysis when no LLM is available."""
        message_lower = user_message.lower()
        
        edit_keywords = ["change", "make", "turn", "convert", "transform", "edit", "modify", "replace"]
        local_keywords = ["the", "this", "that", "background", "foreground", "object", "person", "car", "sky"]
        generate_keywords = ["create", "generate", "draw", "make me", "show me", "i want", "design"]
        
        is_edit = any(kw in message_lower for kw in edit_keywords)
        is_local = any(kw in message_lower for kw in local_keywords)
        is_generate = any(kw in message_lower for kw in generate_keywords)
        
        if has_current_image and is_edit and is_local:
            return IntentAnalysis(
                intent="local_edit",
                raw_prompt=user_message,
                enhanced_prompt=f"{user_message}, high quality, detailed, professional",
                target_object=self._extract_target(message_lower),
                message="I'll help you edit that specific area. Processing your request..."
            )
        elif has_current_image and is_edit:
            return IntentAnalysis(
                intent="global_edit",
                raw_prompt=user_message,
                enhanced_prompt=f"{user_message}, high quality, detailed, professional",
                target_object=None,
                message="I'll apply that change to your entire image. Processing..."
            )
        elif is_generate or not has_current_image:
            return IntentAnalysis(
                intent="generate",
                raw_prompt=user_message,
                enhanced_prompt=f"{user_message}, highly detailed, professional quality, 8k resolution, beautiful composition",
                target_object=None,
                message="I'll generate that image for you. Creating..."
            )
        else:
            return IntentAnalysis(
                intent="chat",
                raw_prompt=user_message,
                enhanced_prompt=None,
                target_object=None,
                message="I'm here to help! You can describe an image you'd like me to create, or upload an existing image to edit it."
            )
    
    def _extract_target(self, message: str) -> str:
        """Extract the target object from a message."""
        common_targets = [
            "background", "foreground", "sky", "ground", "floor", "wall",
            "person", "people", "face", "hair", "eyes", "clothes",
            "car", "vehicle", "building", "tree", "water", "sun", "moon"
        ]
        
        for target in common_targets:
            if target in message:
                return target
        
        return "selected area"


llm_service = LLMService()
