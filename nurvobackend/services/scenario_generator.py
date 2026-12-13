"""Scenario generation service using OpenAI GPT-4o and image generation API."""

import asyncio
import json
import logging
import uuid

from fastapi import HTTPException
from openai import AsyncOpenAI
from pydantic import ValidationError

from config import (
    IMAGE_MODEL,
    IMAGE_QUALITY,
    IMAGE_SIZE,
    IMAGE_TIMEOUT,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    OPENAI_TIMEOUT,
)
from models.scenario import Scenario
from prompts.scenario_generation import TIME_LIMIT_BY_DIFFICULTY, build_scenario_generation_prompt

_MAX_SCENARIO_ATTEMPTS = 2


_client = AsyncOpenAI(api_key=OPENAI_API_KEY)
_logger = logging.getLogger(__name__)

# GPT image models return the image itself, never a URL. It is handed to the browser as
# a data URL, so ask for a compressed JPEG: a PNG this size is a few MB, which is heavy
# to hold per session and close to the response-size cap of serverless hosts.
_IMAGE_OUTPUT_FORMAT = "jpeg"
_IMAGE_OUTPUT_COMPRESSION = 80

# Tracks in-flight image tasks and their resolved data URLs, keyed by session_id.
# A data URL is a few hundred KB, so only the newest results are kept: the client
# fetches its image once, during the briefing, right after it is generated.
_MAX_STORED_IMAGES = 50
_pending: set[str] = set()
_image_results: dict[str, str] = {}

_BACKGROUND_PROMPT = (
    "A realistic, warm hospital ward interior scene. "
    "An elderly patient is resting peacefully in a hospital bed, "
    "wearing a light hospital gown, with medical equipment visible nearby. "
    "Three family members are gathered around the bedside showing care and concern, "
    "some standing and some seated. "
    "Soft natural lighting comes through a large window, creating a calm supportive atmosphere. "
    "Pale blue walls, clean tiled floor, curtains partially drawn. "
    "Taiwanese hospital setting. Photorealistic cinematic wide-angle shot. "
    "No text, no labels, no watermarks, no on-screen captions."
)


def _norm_difficulty(difficulty: str) -> str:
    if difficulty in TIME_LIMIT_BY_DIFFICULTY:
        return difficulty
    return "medium"


async def _call_openai_for_scenario(difficulty: str, topic: str | None = None) -> Scenario:
    """Issue a single GPT-4o call and parse it into a Scenario model."""
    d = _norm_difficulty(difficulty)
    response = await _client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": "You are a nursing education scenario generator. Respond only with valid JSON."},
            {"role": "user", "content": build_scenario_generation_prompt(d, topic)},
        ],
        temperature=0.9,
        timeout=OPENAI_TIMEOUT,
    )

    content = response.choices[0].message.content
    if not content:
        raise HTTPException(status_code=502, detail="OpenAI returned empty response")

    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

    try:
        scenario_data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to parse scenario JSON from OpenAI: {exc}",
        )

    scenario = Scenario(**scenario_data)
    return scenario.model_copy(
        update={"time_limit_seconds": TIME_LIMIT_BY_DIFFICULTY[d]},
    )


async def _generate_scenario_text(difficulty: str, topic: str | None = None) -> Scenario:
    """Generate scenario text with one retry on Pydantic validation failure."""
    last_validation_error: ValidationError | None = None

    for attempt in range(1, _MAX_SCENARIO_ATTEMPTS + 1):
        try:
            return await _call_openai_for_scenario(difficulty, topic)
        except ValidationError as exc:
            last_validation_error = exc
            _logger.warning(
                "Scenario validation failed on attempt %d/%d: %s",
                attempt,
                _MAX_SCENARIO_ATTEMPTS,
                exc.errors(),
            )

    raise HTTPException(
        status_code=502,
        detail=f"Scenario validation failed after retry: {last_validation_error}",
    )


async def _generate_background_image() -> str | None:
    """Ask the image model for a hospital ward background image.

    Returns the image as a data URL on success, or None on failure. Never raises —
    image generation is best-effort, frontend falls back to the static
    hospital_bg.jpg when this returns None.
    """
    try:
        response = await _client.images.generate(
            model=IMAGE_MODEL,
            prompt=_BACKGROUND_PROMPT,
            size=IMAGE_SIZE,
            quality=IMAGE_QUALITY,
            output_format=_IMAGE_OUTPUT_FORMAT,
            output_compression=_IMAGE_OUTPUT_COMPRESSION,
            n=1,
            timeout=IMAGE_TIMEOUT,
        )
        if not response.data or not response.data[0].b64_json:
            _logger.warning("Image generation returned no image data")
            return None
        return f"data:image/{_IMAGE_OUTPUT_FORMAT};base64,{response.data[0].b64_json}"
    except Exception as exc:
        _logger.warning("Image generation failed: %s", exc)
        return None


async def _store_background_image(session_id: str) -> None:
    """Background task: generate image and store result in _image_results."""
    url = await _generate_background_image()
    if url is not None:
        _image_results[session_id] = url
        while len(_image_results) > _MAX_STORED_IMAGES:
            del _image_results[next(iter(_image_results))]  # dicts keep insertion order
    _pending.discard(session_id)


def start_background_image(session_id: str) -> None:
    """Fire image generation as a non-blocking asyncio task."""
    _pending.add(session_id)
    asyncio.create_task(_store_background_image(session_id))


def get_background_image_status(session_id: str) -> tuple[bool, str | None]:
    """Return (is_pending, url). is_pending=True means the image is still being generated."""
    if session_id in _pending:
        return True, None
    return False, _image_results.get(session_id)


async def generate_scenario(
    difficulty: str = "medium", topic: str | None = None
) -> tuple[str, Scenario]:
    """Generate scenario text via GPT-4o and kick off the background image.

    topic, when set (assignment-driven play), steers the scenario's subject.
    """
    try:
        scenario = await _generate_scenario_text(difficulty, topic)
        session_id = str(uuid.uuid4())
        start_background_image(session_id)
        return session_id, scenario

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"OpenAI scenario generation failed: {exc}",
        )
