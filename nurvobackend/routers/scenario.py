"""Scenario generation router."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from config import FAMILY_EMOTION_ENABLED
from db import get_pool
from models.chat import GameSession, SessionStatus
from models.scenario import Scenario
from prompts.patient_conversation import build_patient_prompt
from prompts.family_conversation import build_family_prompt
from routers.deps import get_current_user
from services.family_emotion import initial_scores
from services.scenario_generator import generate_scenario, get_background_image_status
from session_store import create_session

router = APIRouter(prefix="/scenario", tags=["scenario"])


class GenerateScenarioRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    assignment_id: str | None = None


@router.get("/{session_id}/background")
async def get_scenario_background(session_id: str) -> dict:
    """Poll for the generated background image. Returns status=pending until ready."""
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

    Free practice uses the requested difficulty. Assignment-driven play uses the
    assignment's topic and difficulty — but only after verifying server-side that the
    caller is a member of the assignment's class.
    """
    if body.assignment_id:
        async with get_pool().acquire() as conn:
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
        # something to confirm.
        if assignment is None:
            raise HTTPException(status_code=404, detail="找不到作業，或你不在該班級")
        difficulty = assignment["difficulty"]
        topic = assignment["topic"]
    else:
        difficulty = body.difficulty
        topic = None

    session_id, scenario = await generate_scenario(difficulty, topic)

    # Build system prompts for patient and family NPCs
    patient = scenario.patient_profile
    pain = scenario.pain_details
    clinical = scenario.clinical_context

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
        event=clinical.event,
        event_time=clinical.event_time,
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
            event=clinical.event,
            event_time=clinical.event_time,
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
        family_emotion=(
            initial_scores(difficulty, len(family_system_prompts)) if FAMILY_EMOTION_ENABLED else []
        ),
    )
    create_session(game_session)

    # Return scenario without correct_answers
    scenario_dict = scenario.model_dump()
    scenario_dict.pop("correct_answers", None)

    return {
        "session_id": session_id,
        "scenario": scenario_dict,
    }
