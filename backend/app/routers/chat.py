"""Chat / intent planning endpoint.

This endpoint is intentionally *just* the planner — it returns a structured
plan and the frontend decides what to call next (generate / segment / inpaint
/ transform). This keeps the API composable and the chat responsive (the
planner returns in ~1s; long-running model calls are separate requests).
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.llm import Plan, llm_service
from app.storage import get_store

log = logging.getLogger(__name__)
router = APIRouter()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    asset_id: str | None = None
    history: list[ChatMessage] = []


@router.post("/api/chat", response_model=Plan)
async def chat(req: ChatRequest) -> Plan:
    image = None
    if req.asset_id:
        store = get_store()
        if not store.exists(req.asset_id):
            raise HTTPException(status_code=404, detail="asset not found")
        image = store.load(req.asset_id)

    history = [m.model_dump() for m in req.history]
    return await llm_service.plan(req.message, image=image, history=history)
