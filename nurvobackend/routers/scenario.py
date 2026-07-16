"""Scenario generation router."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from constants import CREDITS_PER_GAME
from db import get_pool
from models.chat import GameSession, SessionStatus
from models.scenario import Scenario
from prompts.patient_conversation import build_patient_prompt
from prompts.family_conversation import build_family_prompt
from routers.deps import get_current_user
from services.scenario_generator import generate_scenario, get_background_image_status
from session_store import create_session

router = APIRouter(prefix="/scenario", tags=["scenario"])


class GenerateScenarioRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    assignment_id: str | None = None


@router.get("/{session_id}/background")
async def get_scenario_background(session_id: str) -> dict:
    """Poll for the DALL-E background image. Returns status=pending until ready."""
    is_pending, url = get_background_image_status(session_id)
    if is_pending:
        return {"status": "pending", "url": None}
    return {"status": "ready", "url": url}


class _ScenarioResponse(Scenario):
    """Scenario response that excludes correct_answers from serialization."""

    class Config:
        # We override serialization at the endpoint level instead
        pass


@router.post("/generate")
async def generate_scenario_endpoint(
    body: GenerateScenarioRequest,
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Generate a new scenario and create a game session.

    Free practice deducts credits and uses the requested difficulty. Assignment-driven
    play deducts nothing and uses the assignment's topic and difficulty — but only after
    verifying server-side that the caller is a member of the assignment's class, so a
    client cannot skip payment by inventing an assignment_id.
    """
    pool = get_pool()

    if body.assignment_id:
        async with pool.acquire() as conn:
            assignment = await conn.fetchrow(
                """
                SELECT a.topic, a.difficulty
                FROM public.assignments a
                JOIN public.class_members cm ON cm.class_id = a.class_id
                WHERE a.id = $1 AND cm.user_id = $2
                """,
                uuid.UUID(body.assignment_id),
                uuid.UUID(current_user["id"]),
            )
        # 404, not 403: whether an assignment exists in a class you're not in is not
        # something to confirm. Membership is the gate; no membership, no free game.
        if assignment is None:
            raise HTTPException(status_code=404, detail="找不到作業，或你不在該班級")
        difficulty = assignment["difficulty"]
        topic = assignment["topic"]
        credits_remaining = current_user["credits"]
    else:
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE public.users
                SET credits = credits - $1
                WHERE id = $2 AND credits >= $1
                RETURNING credits
                """,
                CREDITS_PER_GAME,
                uuid.UUID(current_user["id"]),
            )
        if row is None:
            raise HTTPException(status_code=402, detail="點數不足")
        difficulty = body.difficulty
        topic = None
        credits_remaining = row["credits"]

    session_id, scenario = await generate_scenario(difficulty, topic)

    # Build system prompts for patient and family NPCs
    patient = scenario.patient_profile
    pain = scenario.pain_details

    patient_system_prompt = build_patient_prompt(
        name=patient.name,
        age=patient.age,
        gender=patient.gender,
        diagnosis=patient.diagnosis,
        pain_location=pain.location,
        pain_severity=pain.severity,
        pain_type=pain.type,
        pain_duration=pain.duration,
        onset=pain.onset,
        aggravating_factors=pain.aggravating_factors,
        relieving_factors=pain.relieving_factors,
        associated_symptoms=pain.associated_symptoms,
    )

    family_system_prompts = [
        build_family_prompt(
            family_name=fm.name,
            gender=fm.gender,
            relationship=fm.relationship,
            personality=fm.personality,
            emotional_state=fm.emotional_state,
            patient_name=patient.name,
            interjection_triggers=fm.interjection_triggers,
        )
        for fm in scenario.family_members
    ]

    # Create and store game session
    game_session = GameSession(
        session_id=session_id,
        user_id=current_user["id"],
        assignment_id=body.assignment_id,
        scenario_data=scenario.model_dump(),
        status=SessionStatus.BRIEFING,
        patient_system_prompt=patient_system_prompt,
        family_system_prompts=family_system_prompts,
    )
    create_session(game_session)

    # Return scenario without correct_answers
    scenario_dict = scenario.model_dump()
    scenario_dict.pop("correct_answers", None)

    return {
        "session_id": session_id,
        "scenario": scenario_dict,
        "credits_remaining": credits_remaining,
    }
