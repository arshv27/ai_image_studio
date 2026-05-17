"""FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.logging_setup import configure_logging
from app.routers import assets, chat, edit, generate, segment

log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(debug=settings.debug)
    log.info("AI Image Studio API starting")
    log.info("  storage = %s", settings.storage_dir)
    log.info("  max edge = %d, inpaint size = %d", settings.max_edge, settings.inpaint_size)
    log.info(
        "  keys: gemini=%s groq=%s hf=%s fal=%s",
        bool(settings.gemini_api_key),
        bool(settings.groq_api_key),
        bool(settings.hf_api_key),
        bool(settings.fal_key),
    )
    yield
    log.info("AI Image Studio API shutting down")


app = FastAPI(
    title="AI Image Studio API",
    version="1.0.0",
    description="Conversational image generation and editing",
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(assets.router, tags=["assets"])
app.include_router(generate.router, tags=["generate"])
app.include_router(segment.router, tags=["segment"])
app.include_router(edit.router, tags=["edit"])
app.include_router(chat.router, tags=["chat"])


@app.get("/")
async def root():
    return {"name": "AI Image Studio API", "version": app.version, "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "healthy"}
