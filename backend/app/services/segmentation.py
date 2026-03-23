import asyncio
import base64
import os
from typing import Optional, Tuple
from PIL import Image
import io
import numpy as np

from app.config import get_settings
from app.utils.image_processing import (
    decode_base64_image,
    encode_image_to_base64,
    create_colored_mask_overlay,
)


class SegmentationService:
    """Service for image segmentation using local MobileSAM + Gemini for object location."""
    
    def __init__(self):
        self.settings = get_settings()
        self.sam_model = None
        self.model_loaded = False
        self.gemini_model = None
        
        # Try to load local SAM model
        self._init_local_sam()
        # Initialize Gemini for object location
        self._init_gemini()
    
    def _init_local_sam(self):
        """Initialize local MobileSAM model via Ultralytics."""
        try:
            from ultralytics import SAM
            self.sam_model = SAM("mobile_sam.pt")
            self.model_loaded = True
            print("✓ Local MobileSAM loaded")
        except Exception as e:
            print(f"⚠️ Failed to load local SAM: {e}")
            self.model_loaded = False
    
    def _init_gemini(self):
        """Initialize Gemini for object location detection."""
        if self.settings.gemini_api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.settings.gemini_api_key)
                # Try gemini-1.5-flash which may have separate quota
                self.gemini_model = genai.GenerativeModel("gemini-1.5-flash")
                print("✓ Gemini initialized for object location")
            except Exception as e:
                print(f"⚠️ Gemini init failed: {e}")
    
    async def segment_point(
        self,
        image: str,
        x: float,
        y: float
    ) -> dict:
        """Generate a segmentation mask for a clicked point using local MobileSAM."""
        if self.model_loaded:
            try:
                return await self._segment_with_local_sam_point(image, x, y)
            except Exception as e:
                print(f"⚠️ Local SAM point segmentation failed: {e}")
        
        return await self._generate_placeholder_mask(image, x, y)
    
    async def segment_text(
        self,
        image: str,
        target: str
    ) -> dict:
        """
        Segment a target object using text description.
        Uses Gemini to locate the object, then SAM to segment it.
        """
        # First, try to locate the object using Gemini
        location = await self._locate_object_with_gemini(image, target)
        
        if location:
            x, y = location
            print(f"📍 Gemini located '{target}' at ({x:.2f}, {y:.2f})")
        else:
            # Fallback to center if Gemini fails
            x, y = 0.5, 0.5
            print(f"⚠️ Couldn't locate '{target}', using center point")
        
        # Use SAM to segment at that point
        if self.model_loaded:
            try:
                return await self._segment_with_local_sam_point(image, x, y)
            except Exception as e:
                print(f"⚠️ Local SAM failed: {e}")
        
        return await self._generate_placeholder_mask(image, x, y)
    
    async def _locate_object_with_gemini(self, image: str, target: str) -> Optional[Tuple[float, float]]:
        """Use Gemini vision to locate an object in the image."""
        if not self.gemini_model:
            return None
        
        try:
            # Prepare image for Gemini
            if image.startswith("data:"):
                image_data = image.split(",")[1]
            else:
                image_data = image
            
            image_bytes = base64.b64decode(image_data)
            
            prompt = f"""Look at this image and find the {target}.
            
Return ONLY the approximate center coordinates of the {target} as two numbers between 0 and 1:
- First number: horizontal position (0 = left edge, 1 = right edge)
- Second number: vertical position (0 = top edge, 1 = bottom edge)

Format: x,y (example: 0.3,0.6)

If you cannot find the {target}, respond with: not found"""

            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.gemini_model.generate_content([
                    {"mime_type": "image/png", "data": image_bytes},
                    prompt
                ])
            )
            
            result_text = response.text.strip().lower()
            
            if "not found" in result_text:
                return None
            
            # Parse coordinates
            # Handle various formats: "0.3,0.6" or "0.3, 0.6" or "(0.3, 0.6)"
            result_text = result_text.replace("(", "").replace(")", "").replace(" ", "")
            parts = result_text.split(",")
            
            if len(parts) >= 2:
                x = float(parts[0])
                y = float(parts[1])
                # Clamp to valid range
                x = max(0.1, min(0.9, x))
                y = max(0.1, min(0.9, y))
                return (x, y)
            
            return None
            
        except Exception as e:
            print(f"⚠️ Gemini object location failed: {e}")
            return None
    
    async def _segment_with_local_sam_point(self, image: str, x: float, y: float) -> dict:
        """Use local MobileSAM with point prompt for segmentation."""
        
        # Decode image
        pil_image = decode_base64_image(image)
        width, height = pil_image.size
        
        # Convert normalized coords to pixel coords
        pixel_x = int(x * width)
        pixel_y = int(y * height)
        
        print(f"🎯 Running local SAM at point ({pixel_x}, {pixel_y})...")
        
        # Save image temporarily for SAM
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            pil_image.save(tmp.name)
            tmp_path = tmp.name
        
        try:
            # Run SAM in a thread pool to not block async
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None,
                lambda: self.sam_model(
                    tmp_path,
                    points=[[pixel_x, pixel_y]],
                    labels=[1],  # 1 = foreground
                )
            )
            
            # Get the mask from results
            if results and len(results) > 0 and results[0].masks is not None:
                # Get the first mask
                mask_data = results[0].masks.data[0].cpu().numpy()
                
                # Convert to binary mask (0-255)
                binary_np = (mask_data * 255).astype(np.uint8)
                
                # Resize to match original image if needed
                if binary_np.shape != (height, width):
                    mask_pil = Image.fromarray(binary_np, mode="L")
                    mask_pil = mask_pil.resize((width, height), Image.NEAREST)
                    binary_np = np.array(mask_pil)
                
                # Check mask coverage
                white_pixels = np.sum(binary_np > 127)
                coverage = white_pixels / binary_np.size * 100
                print(f"✓ SAM mask: {coverage:.1f}% coverage ({white_pixels:,} pixels)")
                
                return self._process_binary_mask(binary_np, width, height)
            else:
                raise Exception("SAM returned no masks")
                
        finally:
            # Clean up temp file
            os.unlink(tmp_path)
    
    def _process_binary_mask(self, binary_np: np.ndarray, width: int, height: int) -> dict:
        """Process a binary mask into the required output format."""
        
        # Create colored overlay for visual feedback
        mask_pil = Image.fromarray(binary_np, mode="L")
        colored_mask = create_colored_mask_overlay(mask_pil)
        colored_mask_base64 = encode_image_to_base64(colored_mask.convert("RGB"))
        
        # Encode binary mask for inpainting
        binary_mask_base64 = self._encode_binary_mask(binary_np)
        
        # Calculate bounds
        rows = np.any(binary_np > 127, axis=1)
        cols = np.any(binary_np > 127, axis=0)
        
        if rows.any() and cols.any():
            y_min, y_max = np.where(rows)[0][[0, -1]]
            x_min, x_max = np.where(cols)[0][[0, -1]]
        else:
            x_min, y_min, x_max, y_max = 0, 0, width, height
        
        return {
            "mask": colored_mask_base64,
            "binaryMask": binary_mask_base64,
            "bounds": {
                "x": int(x_min),
                "y": int(y_min),
                "width": int(x_max - x_min),
                "height": int(y_max - y_min),
            }
        }
    
    def _encode_binary_mask(self, mask_np: np.ndarray) -> str:
        """Encode a binary numpy mask to base64 data URI."""
        mask_image = Image.fromarray(mask_np.astype(np.uint8), mode="L")
        buffer = io.BytesIO()
        mask_image.save(buffer, format="PNG")
        buffer.seek(0)
        mask_base64 = base64.b64encode(buffer.read()).decode("utf-8")
        return f"data:image/png;base64,{mask_base64}"
    
    async def _generate_placeholder_mask(
        self,
        image: str,
        x: float,
        y: float,
        radius: float = 0.12
    ) -> dict:
        """Fallback: Generate a circular placeholder mask at the specified location."""
        pil_image = decode_base64_image(image)
        width, height = pil_image.size
        
        center_x = int(x * width)
        center_y = int(y * height)
        mask_radius = int(min(width, height) * radius)
        
        y_coords, x_coords = np.ogrid[:height, :width]
        dist_from_center = np.sqrt((x_coords - center_x)**2 + (y_coords - center_y)**2)
        
        mask_np = np.zeros((height, width), dtype=np.uint8)
        mask_np[dist_from_center <= mask_radius] = 255
        
        print(f"⚠️ Using circular fallback mask at ({x:.2f}, {y:.2f})")
        
        return self._process_binary_mask(mask_np, width, height)


segmentation_service = SegmentationService()
