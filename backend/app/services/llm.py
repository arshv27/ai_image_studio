"""LLM service: routes user intent and returns a structured plan.

The plan tells the frontend what to do next. We try Gemini first (it's
multimodal — it can look at the current image and give us a bounding box for
the target object in one shot), and fall back to Groq for text-only routing.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field

from app.config import get_settings

log = logging.getLogger(__name__)


Intent = Literal["generate", "edit_local", "edit_global", "chat"]


class TargetBox(BaseModel):
    """Bounding box in normalized [0, 1] image coordinates."""
    x0: float = Field(ge=0.0, le=1.0)
    y0: float = Field(ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)


class Plan(BaseModel):
    intent: Intent
    message: str
    prompt: str | None = None
    target_object: str | None = None
    target_box: TargetBox | None = None
    negative_prompt: str | None = None


SYSTEM_PROMPT = """You route user messages for an AI image studio. Reply with **JSON only**.

Schema:
{
  "intent": "generate" | "edit_local" | "edit_global" | "chat",
  "message": "<short reply to show the user>",
  "prompt": "<detailed image prompt, or null for chat>",
  "target_object": "<noun for the region to edit, or null>",
  "target_box": {"x0":..,"y0":..,"x1":..,"y1":..}  // normalized 0..1, only when you can see the object
  "negative_prompt": "<things to avoid, or null>"
}

Intents:
- generate: no image yet, or user wants a brand-new image.
- edit_local: change ONE part of the current image (object, region, attribute of one thing).
  prompt = what the masked region should become, written as a self-contained scene description.
  target_object = the noun the user mentioned. target_box = where you see it (only if confident).
- edit_global: a change that affects the whole image (style, palette, weather, time-of-day, "make it a painting").
  prompt = full re-description of the image with the change applied.
- chat: question, greeting, or you need clarification. prompt = null.

Prompt-writing rules:
- Write camera-ready descriptions. Subject, setting, lighting, mood, style, quality terms.
- Don't moralize or hedge. Don't say "I'll..." in the prompt.
- For local edits, the prompt fills the masked area only — describe just that.

Example (no image, user: "a cyberpunk cat"):
{"intent":"generate","message":"Generating a cyberpunk cat.","prompt":"A sleek cybernetic cat with glowing neon-blue circuit patterns on black fur, perched on a rain-slick rooftop, neon signs reflecting on wet asphalt, cinematic moody lighting, ultra-detailed, 8k","target_object":null,"target_box":null,"negative_prompt":"blurry, low quality, text, watermark"}

Example (image of dog on grass, user: "make it a puppy"):
{"intent":"edit_local","message":"Turning the dog into a puppy.","prompt":"a cute golden retriever puppy sitting on grass, fluffy fur, soft natural lighting, photorealistic, high detail","target_object":"dog","target_box":{"x0":0.32,"y0":0.45,"x1":0.71,"y1":0.88},"negative_prompt":"blurry, deformed, extra limbs"}

Example (image of beach, user: "make it sunset"):
{"intent":"edit_global","message":"Re-rendering as a sunset scene.","prompt":"A wide tropical beach at golden-hour sunset, warm orange and pink sky, long shadows, gentle waves catching the light, cinematic, high detail","target_object":null,"target_box":null,"negative_prompt":"washed out, low contrast"}
"""


class LLMService:
    def __init__(self) -> None:
        s = get_settings()
        self._gemini = None
        self._groq = None

        if s.gemini_api_key:
            try:
                import google.generativeai as genai

                genai.configure(api_key=s.gemini_api_key)
                self._gemini = genai.GenerativeModel(
                    model_name="gemini-2.5-flash",
                    generation_config={
                        "temperature": 0.6,
                        "response_mime_type": "application/json",
                        "max_output_tokens": 1024,
                    },
                )
                log.info("Gemini 2.5 Flash ready")
            except Exception as exc:
                log.warning("Gemini init failed: %s", exc)

        if s.groq_api_key:
            try:
                from groq import AsyncGroq

                self._groq = AsyncGroq(api_key=s.groq_api_key)
                log.info("Groq fallback ready")
            except Exception as exc:
                log.warning("Groq init failed: %s", exc)

    async def plan(
        self,
        message: str,
        image: Image.Image | None = None,
        history: list[dict] | None = None,
    ) -> Plan:
        if self._gemini is not None:
            try:
                return await self._plan_gemini(message, image, history)
            except Exception as exc:
                log.warning("Gemini plan failed (%s) — falling back", exc)

        if self._groq is not None:
            try:
                return await self._plan_groq(message, image is not None, history)
            except Exception as exc:
                log.warning("Groq plan failed (%s) — using heuristic", exc)

        return self._heuristic(message, image is not None)

    async def _plan_gemini(
        self,
        message: str,
        image: Image.Image | None,
        history: list[dict] | None,
    ) -> Plan:
        parts: list = []
        if image is not None:
            # Gemini accepts PIL Images directly.
            parts.append(image)

        text = SYSTEM_PROMPT + "\n\n"
        if history:
            text += "Recent conversation:\n"
            for m in history[-6:]:
                text += f"{m.get('role', 'user')}: {m.get('content', '')}\n"
            text += "\n"
        if image is not None:
            text += (
                "Context: an image IS currently loaded (attached above). "
                "If the user wants to change it, choose edit_local or edit_global.\n"
            )
        else:
            text += (
                "Context: NO image is loaded yet. The user has nothing on the canvas. "
                "If they describe a scene or want anything visual, use intent=generate.\n"
            )
        text += f'User: "{message}"\n\nJSON response:'
        parts.append(text)

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None, lambda: self._gemini.generate_content(parts)
        )
        return self._parse(response.text, raw=message)

    async def _plan_groq(
        self,
        message: str,
        has_image: bool,
        history: list[dict] | None,
    ) -> Plan:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            for m in history[-6:]:
                messages.append(
                    {"role": m.get("role", "user"), "content": m.get("content", "")}
                )
        ctx = "The user has an image loaded.\n" if has_image else "No image is loaded yet.\n"
        messages.append({"role": "user", "content": ctx + message})

        resp = await self._groq.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.6,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
        return self._parse(resp.choices[0].message.content, raw=message)

    def _parse(self, text: str, raw: str) -> Plan:
        data = json.loads(text)
        box_data = data.get("target_box")
        target_box = None
        if isinstance(box_data, dict):
            try:
                target_box = TargetBox(**box_data)
            except Exception:
                target_box = None

        return Plan(
            intent=data.get("intent", "chat"),
            message=data.get("message", "OK."),
            prompt=data.get("prompt"),
            target_object=data.get("target_object"),
            target_box=target_box,
            negative_prompt=data.get("negative_prompt") or "blurry, low quality, deformed",
        )

    def _heuristic(self, message: str, has_image: bool) -> Plan:
        lo = message.lower()
        edit_kw = ("change", "make", "turn", "remove", "add", "replace", "convert", "edit")
        gen_kw = ("create", "generate", "draw", "design", "show me", "i want", "imagine")

        if has_image and any(k in lo for k in edit_kw):
            return Plan(
                intent="edit_local",
                message="Editing the selected area.",
                prompt=f"{message}, high quality, detailed",
                target_object=None,
                negative_prompt="blurry, low quality",
            )
        if any(k in lo for k in gen_kw) or not has_image:
            return Plan(
                intent="generate",
                message="Generating an image.",
                prompt=f"{message}, highly detailed, professional quality, 8k",
                negative_prompt="blurry, low quality",
            )
        return Plan(intent="chat", message="How can I help with your image?")


llm_service = LLMService()
