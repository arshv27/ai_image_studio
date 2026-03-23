from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import get_settings
from app.routers import chat, upload, segment, generate


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup/shutdown events."""
    print("🚀 AI Image Studio Backend starting...")
    settings = get_settings()
    print(f"   Target image size: {settings.target_image_size}x{settings.target_image_size}")
    print(f"   Debug mode: {settings.debug}")
    yield
    print("👋 AI Image Studio Backend shutting down...")


app = FastAPI(
    title="AI Image Studio API",
    description="Backend API for conversational image generation and editing",
    version="0.1.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(upload.router, prefix="/api", tags=["upload"])
app.include_router(segment.router, prefix="/api", tags=["segment"])
app.include_router(generate.router, prefix="/api", tags=["generate"])


@app.get("/")
async def root():
    return {
        "name": "AI Image Studio API",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
