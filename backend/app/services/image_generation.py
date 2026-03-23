import asyncio
from typing import Optional
from PIL import Image

from app.config import get_settings
from app.utils.image_processing import encode_image_to_base64, pad_image_to_square


class ImageGenerationService:
    """Service for text-to-image generation using FLUX.1-schnell via Hugging Face."""
    
    def __init__(self):
        self.settings = get_settings()
        self.client = None
        
        if self.settings.hf_api_key:
            try:
                from huggingface_hub import InferenceClient
                self.client = InferenceClient(api_key=self.settings.hf_api_key)
                print("✓ HuggingFace InferenceClient initialized (FLUX.1-schnell)")
            except Exception as e:
                print(f"✗ HF InferenceClient init failed: {e}")
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        width: int = 1024,
        height: int = 1024,
        num_inference_steps: int = 4,
    ) -> dict:
        """
        Generate an image from a text prompt using FLUX.1-schnell.
        
        Returns:
            dict with 'image' (base64) and 'dimensions'
        """
        if not self.client:
            return await self._generate_placeholder(prompt, width, height)
        
        loop = asyncio.get_event_loop()
        
        try:
            print(f"Generating image with FLUX.1-schnell...")
            
            image = await loop.run_in_executor(
                None,
                lambda: self.client.text_to_image(
                    prompt=prompt,
                    model="black-forest-labs/FLUX.1-schnell",
                )
            )
            
            if image.mode != "RGB":
                image = image.convert("RGB")
            
            padded_image, metadata = pad_image_to_square(
                image,
                target_size=self.settings.target_image_size
            )
            
            base64_image = encode_image_to_base64(padded_image)
            
            print(f"✓ Image generated successfully ({image.size[0]}x{image.size[1]})")
            return {
                "image": base64_image,
                "dimensions": {
                    "width": self.settings.target_image_size,
                    "height": self.settings.target_image_size,
                    "originalWidth": image.width,
                    "originalHeight": image.height,
                }
            }
            
        except Exception as e:
            error_msg = str(e)
            print(f"Image generation error: {error_msg}")
            
            if "401" in error_msg or "unauthorized" in error_msg.lower():
                raise Exception("Invalid HF API key. Please check your HF_API_KEY.")
            elif "429" in error_msg or "rate limit" in error_msg.lower():
                raise Exception("Rate limit exceeded. Please wait a moment and try again.")
            elif "402" in error_msg or "payment" in error_msg.lower():
                raise Exception("This requires paid credits. Using placeholder instead.")
            else:
                raise Exception(f"Image generation failed: {error_msg}")
    
    async def _generate_placeholder(
        self,
        prompt: str,
        width: int,
        height: int
    ) -> dict:
        """Generate a placeholder image when API key is not configured."""
        from PIL import ImageDraw, ImageFont
        
        image = Image.new("RGB", (width, height), color=(30, 30, 40))
        draw = ImageDraw.Draw(image)
        
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
            small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        except:
            font = ImageFont.load_default()
            small_font = font
        
        title = "AI Image Studio"
        draw.text((width // 2, height // 3), title, fill=(99, 102, 241), anchor="mm", font=font)
        
        wrapped_prompt = prompt[:100] + "..." if len(prompt) > 100 else prompt
        draw.text(
            (width // 2, height // 2),
            f'Prompt: "{wrapped_prompt}"',
            fill=(148, 163, 184),
            anchor="mm",
            font=small_font
        )
        
        draw.text(
            (width // 2, height * 2 // 3),
            "Configure HF_API_KEY to enable real generation",
            fill=(100, 100, 100),
            anchor="mm",
            font=small_font
        )
        
        draw.rectangle(
            [(20, 20), (width - 20, height - 20)],
            outline=(50, 50, 70),
            width=2
        )
        
        base64_image = encode_image_to_base64(image)
        
        return {
            "image": base64_image,
            "dimensions": {
                "width": width,
                "height": height,
                "originalWidth": width,
                "originalHeight": height,
            }
        }


image_generation_service = ImageGenerationService()
