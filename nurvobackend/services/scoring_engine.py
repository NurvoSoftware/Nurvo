"""Scoring engine service - dual-track ISBAR + Jefferson empathy evaluation via GPT-4o."""

import json
import logging

from fastapi import HTTPException
from openai import AsyncOpenAI
from pydantic import ValidationError

from config import OPENAI_API_KEY, OPENAI_MODEL, OPENAI_TIMEOUT
from models.chat import GameSession
from models.score import CoachingSummary, IsbarEvaluation, JseEvaluation, ScoreResult
from prompts.scoring import SCORING_SYSTEM_PROMPT, build_scoring_user_message

logger = logging.getLogger(__name__)

_client = AsyncOpenAI(api_key=OPENAI_API_KEY)

# Low temperature: the same transcript should get (nearly) the same score — the
# expert-validity study compares AI scores with human raters.
_TEMPERATURE = 0.15


def _determine_level_label(score: int) -> str:
    """Determine level label from overall score."""
    if score >= 85:
        return "優秀"
    if score >= 70:
        return "良好"
    if score >= 55:
        return "尚可"
    return "待改進"


async def evaluate_session(session: GameSession) -> ScoreResult:
    """Score the session; raise 502 rather than return a score the rubric doesn't allow."""
    try:
        response = await _client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SCORING_SYSTEM_PROMPT},
                {"role": "user", "content": build_scoring_user_message(session)},
            ],
            temperature=_TEMPERATURE,
            response_format={"type": "json_object"},
            timeout=OPENAI_TIMEOUT,
        )
    except Exception as exc:
        logger.error("Scoring request failed: %s", exc)
        raise HTTPException(status_code=502, detail="Scoring request failed") from exc

    content = response.choices[0].message.content
    if not content:
        raise HTTPException(status_code=502, detail="OpenAI returned empty response")

    try:
        raw = json.loads(content)
        # The model's own total_score fields are ignored: the models recompute them.
        isbar = IsbarEvaluation.model_validate(raw["isbar_evaluation"])
        jse = JseEvaluation.model_validate(raw["jse_evaluation"])
        coaching = CoachingSummary.model_validate(raw["overall_coaching_summary"])
    except (json.JSONDecodeError, KeyError, TypeError, ValidationError) as exc:
        logger.error("Scoring output rejected: %s", exc)
        raise HTTPException(status_code=502, detail="Scoring output did not match the rubric") from exc

    overall = isbar.total_score
    return ScoreResult(
        session_id=session.session_id,
        overall_score=overall,
        level_label=_determine_level_label(overall),
        isbar_evaluation=isbar,
        jse_evaluation=jse,
        coaching_summary=coaching,
    )
