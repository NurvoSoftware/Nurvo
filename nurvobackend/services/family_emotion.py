"""Family emotion: each relative's 0-10 score, moved by JSE behaviour in the nurse's sentences.

A small model reads one sentence on the three JSE factors (positive / negative / none);
everything after that is arithmetic here, so the same behaviour always has the same
effect. The score never reaches the grade, the database or the client.

The numbers below (start scores, one point per factor, gaps) are engineering choices,
not part of the Jefferson scale. They are kept together so they can be tuned with the
researcher.
"""

import asyncio
import json
import logging

from openai import AsyncOpenAI

from config import OPENAI_API_KEY, OPENAI_CONVERSATION_MODEL
from models.chat import ChatMessage
from prompts.empathy_signal import (
    EMPATHY_SIGNAL_SYSTEM_PROMPT,
    FACTORS,
    build_empathy_signal_user_message,
)

logger = logging.getLogger(__name__)

# No retries: the SDK's default two would triple the time a relative's reply can wait.
_client = AsyncOpenAI(api_key=OPENAI_API_KEY, max_retries=0)

MAX_SCORE = 10
_START_SCORE = {"easy": 4, "medium": 6, "hard": 8}
_POINTS = {"positive": -1, "negative": 1, "none": 0}
# level -> nurse sentences that must pass since the last interjection; None = never interjects.
_INTERJECTION_GAP: dict[int, int | None] = {1: None, 2: 3, 3: 2, 4: 1, 5: 1}

# The family member's reply waits for this call, so it must not hang on a slow model.
# Enforced twice: as the HTTP timeout, and as a hard limit on the whole call.
_JUDGE_TIMEOUT_SECONDS = 8

Signal = dict[str, str]  # factor -> "positive" | "negative" | "none"


def initial_scores(difficulty: str, family_count: int) -> list[int]:
    return [_START_SCORE.get(difficulty, _START_SCORE["medium"])] * family_count


def interjection_gap(level: int) -> int | None:
    return _INTERJECTION_GAP[level]


def apply_signal(scores: list[int], target: str, signal: Signal) -> list[int]:
    """Scores after a nurse sentence addressed to `target` ('patient' or 'family_N').

    Each factor is worth one point. Said to a relative, the sum moves that relative.
    Said to the patient, coldness upsets every relative watching, but empathy calms
    nobody: a relative's emotion only drops when the nurse answers that relative.
    """
    delta = sum(_POINTS[signal[factor]] for factor in FACTORS)
    if delta == 0:
        return scores
    if target == "patient":
        if delta < 0:
            return scores
        affected = set(range(len(scores)))
    else:
        affected = {int(target.split("_")[1])}
    return [
        min(MAX_SCORE, max(0, score + delta)) if index in affected else score
        for index, score in enumerate(scores)
    ]


async def judge_nurse_message(
    history: list[ChatMessage], nurse_message: str, target: str
) -> Signal | None:
    """Read one nurse sentence on the three JSE factors. Never raises: a failed reading is None.

    history is the conversation before the sentence. Warnings here carry no model output:
    it can echo the nurse's sentence, which stays out of the log.
    """
    try:
        response = await asyncio.wait_for(
            _client.chat.completions.create(
                model=OPENAI_CONVERSATION_MODEL,
                messages=[
                    {"role": "system", "content": EMPATHY_SIGNAL_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": build_empathy_signal_user_message(history, nurse_message, target),
                    },
                ],
                temperature=0,
                max_tokens=60,
                timeout=_JUDGE_TIMEOUT_SECONDS,
                response_format={"type": "json_object"},
            ),
            _JUDGE_TIMEOUT_SECONDS,
        )
        data = json.loads(response.choices[0].message.content or "")
    except Exception as exc:
        logger.warning("empathy reading failed, treated as no signal: %r", exc)
        return None

    if not isinstance(data, dict):
        logger.warning(
            "empathy reading was a JSON %s, not an object; treated as no signal", type(data).__name__
        )
        return None

    signal: Signal = {}
    for factor in FACTORS:
        label = data.get(factor, "none")
        if not isinstance(label, str) or label not in _POINTS:
            logger.warning("empathy reading gave an unknown label for %s, treated as none", factor)
            label = "none"
        signal[factor] = label
    return signal
