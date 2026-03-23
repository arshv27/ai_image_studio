from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # API Keys
    gemini_api_key: str = ""  # Primary LLM (Google AI Studio)
    groq_api_key: str = ""    # Fallback LLM
    hf_api_key: str = ""      # Hugging Face for image generation
    fal_key: str = ""         # fal.ai for SDXL inpainting
    
    # Server Config
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True
    
    # Image Processing
    target_image_size: int = 1024
    padding_color: str = "black"
    
    # CORS Origins
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    
    # Model Endpoints (Hugging Face Inference Providers)
    flux_model_id: str = "black-forest-labs/FLUX.1-schnell"
    sdxl_model_id: str = "stabilityai/stable-diffusion-xl-base-1.0"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
