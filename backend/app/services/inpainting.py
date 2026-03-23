import asyncio
import base64
import os
from typing import Optional
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import io
import httpx

from app.config import get_settings
from app.utils.image_processing import (
    decode_base64_image,
    encode_image_to_base64,
    pad_image_to_square,
)


class InpaintingService:
    """
    Service for true image inpainting using fal.ai's SDXL Inpainting.
    This preserves the original image and only modifies the masked region.
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.fal_client = None
        self.hf_client = None
        
        # Initialize fal.ai client
        if self.settings.fal_key:
            try:
                import fal_client
                os.environ["FAL_KEY"] = self.settings.fal_key
                self.fal_client = fal_client
                print("✓ fal.ai inpainting client initialized (SDXL Inpainting)")
            except Exception as e:
                print(f"✗ fal.ai client init failed: {e}")
        else:
            print("⚠️ No FAL_KEY - inpainting will fall back to regeneration")
        
        # Initialize HF client as fallback
        if self.settings.hf_api_key:
            try:
                from huggingface_hub import InferenceClient
                self.hf_client = InferenceClient(api_key=self.settings.hf_api_key)
                print("✓ HF client initialized (fallback for regeneration)")
            except Exception as e:
                print(f"✗ HF client init failed: {e}")
    
    async def inpaint(
        self,
        image: str,
        mask: str,
        prompt: str,
        negative_prompt: Optional[str] = None,
    ) -> dict:
        """
        Inpaint a masked region using fal.ai SDXL Inpainting.
        Only the white areas of the mask will be modified.
        """
        if self.fal_client:
            try:
                return await self._inpaint_with_fal(image, mask, prompt, negative_prompt)
            except Exception as e:
                print(f"⚠️ fal.ai inpainting error: {e}")
                print("   Falling back to regeneration...")
        
        # Fallback to regeneration
        if self.hf_client:
            return await self._regenerate_with_prompt(prompt)
        
        return await self._generate_placeholder(image, "inpaint", prompt)
    
    async def _inpaint_with_fal(
        self,
        image: str,
        mask: str,
        prompt: str,
        negative_prompt: Optional[str] = None
    ) -> dict:
        """Use fal.ai SDXL Inpainting for true local edits."""
        
        # Create binary mask (white = area to edit)
        binary_mask = self._create_binary_mask(mask)
        
        # Prepare image as data URI
        if not image.startswith("data:"):
            image_uri = f"data:image/png;base64,{image}"
        else:
            image_uri = image
        
        # Log mask coverage
        mask_image = decode_base64_image(mask)
        import numpy as np
        mask_np = np.array(mask_image.convert("L"))
        white_pixels = np.sum(mask_np > 127)
        coverage = white_pixels / mask_np.size * 100
        print(f"🎭 Mask coverage: {coverage:.1f}% of image will be edited")
        print(f"🖌️ Inpainting with fal.ai SDXL: {prompt[:60]}...")
        
        loop = asyncio.get_event_loop()
        
        # Call fal.ai inpainting API with higher quality settings
        result = await loop.run_in_executor(
            None,
            lambda: self.fal_client.subscribe(
                "fal-ai/inpaint",
                arguments={
                    "model_name": "diffusers/stable-diffusion-xl-1.0-inpainting-0.1",
                    "prompt": prompt,
                    "negative_prompt": negative_prompt or "blurry, low quality, distorted, deformed, ugly, bad anatomy, watermark, text",
                    "image_url": image_uri,
                    "mask_url": binary_mask,
                    "num_inference_steps": 50,  # More steps = better quality
                    "guidance_scale": 8.5,      # Higher = more prompt adherence
                }
            )
        )
        
        # Get the result image URL
        image_url = result.get("image", {}).get("url")
        if not image_url:
            raise Exception("No image returned from fal.ai")
        
        print(f"✓ fal.ai inpainting complete, downloading result...")
        
        # Download the result
        async with httpx.AsyncClient() as client:
            response = await client.get(image_url)
            response.raise_for_status()
            image_bytes = response.content
        
        # Process result
        result_image = Image.open(io.BytesIO(image_bytes))
        if result_image.mode != "RGB":
            result_image = result_image.convert("RGB")
        
        # Pad to standard size
        padded_image, metadata = pad_image_to_square(
            result_image,
            target_size=self.settings.target_image_size
        )
        
        base64_image = encode_image_to_base64(padded_image)
        
        print(f"✓ Inpainting complete ({result_image.size[0]}x{result_image.size[1]})")
        return {
            "image": base64_image,
            "dimensions": {
                "width": self.settings.target_image_size,
                "height": self.settings.target_image_size,
                "originalWidth": result_image.width,
                "originalHeight": result_image.height,
            }
        }
    
    def _create_binary_mask(self, colored_mask: str) -> str:
        """
        Convert mask to binary format.
        fal.ai expects: Black = preserve, White = inpaint
        """
        mask_image = decode_base64_image(colored_mask)
        
        import numpy as np
        
        # Convert to grayscale
        if mask_image.mode != "L":
            gray_mask = mask_image.convert("L")
            mask_np = np.array(gray_mask)
            # Threshold: anything above 20 becomes white (area to inpaint)
            binary_np = np.where(mask_np > 20, 255, 0).astype(np.uint8)
            binary_mask = Image.fromarray(binary_np, mode="L")
        else:
            binary_mask = mask_image
        
        # Encode to data URI
        buffer = io.BytesIO()
        binary_mask.save(buffer, format="PNG")
        buffer.seek(0)
        mask_base64 = base64.b64encode(buffer.read()).decode("utf-8")
        
        return f"data:image/png;base64,{mask_base64}"
    
    async def image_to_image(
        self,
        image: str,
        prompt: str,
        strength: float = 0.75,
        negative_prompt: Optional[str] = None,
    ) -> dict:
        """Global image transformation - regenerates with new prompt."""
        if self.hf_client:
            return await self._regenerate_with_prompt(prompt)
        return await self._generate_placeholder(image, "img2img", prompt)
    
    async def _regenerate_with_prompt(self, prompt: str) -> dict:
        """Fallback: Regenerate entire image with FLUX."""
        loop = asyncio.get_event_loop()
        
        try:
            print(f"⚠️ Regenerating entire image: {prompt[:60]}...")
            
            image = await loop.run_in_executor(
                None,
                lambda: self.hf_client.text_to_image(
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
            
            print(f"✓ Image regenerated ({image.size[0]}x{image.size[1]})")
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
            print(f"Regeneration error: {e}")
            raise Exception(f"Image editing failed: {str(e)}")
    
    async def _generate_placeholder(
        self,
        source_image: str,
        operation: str,
        prompt: str
    ) -> dict:
        """Generate placeholder for testing."""
        pil_image = decode_base64_image(source_image)
        
        result = pil_image.copy()
        result = result.filter(ImageFilter.GaussianBlur(radius=2))
        
        enhancer = Image.new("RGB", result.size, (99, 102, 241))
        result = Image.blend(result, enhancer, 0.1)
        
        draw = ImageDraw.Draw(result)
        
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
            small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
        except:
            font = ImageFont.load_default()
            small_font = font
        
        width, height = result.size
        
        draw.rectangle(
            [(width//4, height//3), (width*3//4, height*2//3)],
            fill=(30, 30, 40, 200),
            outline=(99, 102, 241)
        )
        
        draw.text(
            (width // 2, height // 2 - 20),
            f"[{operation.upper()} PREVIEW]",
            fill=(99, 102, 241),
            anchor="mm",
            font=font
        )
        
        truncated_prompt = prompt[:50] + "..." if len(prompt) > 50 else prompt
        draw.text(
            (width // 2, height // 2 + 10),
            f'"{truncated_prompt}"',
            fill=(148, 163, 184),
            anchor="mm",
            font=small_font
        )
        
        draw.text(
            (width // 2, height // 2 + 35),
            "Add FAL_KEY for true inpainting",
            fill=(100, 100, 100),
            anchor="mm",
            font=small_font
        )
        
        padded_result, metadata = pad_image_to_square(
            result,
            target_size=self.settings.target_image_size
        )
        
        base64_result = encode_image_to_base64(padded_result)
        
        return {
            "image": base64_result,
            "dimensions": {
                "width": self.settings.target_image_size,
                "height": self.settings.target_image_size,
                "originalWidth": result.width,
                "originalHeight": result.height,
            }
        }


inpainting_service = InpaintingService()
