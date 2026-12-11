"""What a class export is built from: the sessions a class may see, as plain dicts.

One query decides visibility, so the three builders (handbook, transcripts, gradebook)
never see a session the caller should not have.
"""

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, TypedDict

DIFFICULTY_LABEL = {"easy": "入門", "medium": "標準", "hard": "進階"}

# Taiwan has no daylight saving, so a fixed offset is exact — and unlike zoneinfo it
# needs no tz database, which stock Python on Windows does not ship.
_TAIPEI = timezone(timedelta(hours=8))


class ExportSession(TypedDict):
    session_id: str
    student_id: str
    student_name: str | None
    student_email: str
    difficulty: str
    completed_at: datetime
    chat_messages: list[dict[str, Any]]
    patient_record: str | None  # None for sessions played before the record was stored
    patient_name: str | None
    patient_age: int | None
    patient_gender: str | None
    patient_diagnosis: str | None
    patient_medications: list[str]
    patient_medical_history: list[str]
    patient_allergies: list[str]
    clinical_context: dict[str, Any] | None  # None for pre-ISBAR sessions
    family_members: list[dict[str, str]]  # name / relationship / emotional_state
    overall_score: int
    level_label: str
    isbar_evaluation: dict[str, Any] | None
    jse_evaluation: dict[str, Any] | None


def is_new_format(session: ExportSession) -> bool:
    """Scored on the ISBAR + JSE rubric (as opposed to the five legacy dimensions)."""
    return bool(session["isbar_evaluation"]) and bool(session["jse_evaluation"])


# Characters XML cannot carry. Both .docx and .xlsx are XML underneath, and both libraries
# raise on these rather than drop them — so one stray character pasted into a record or
# emitted by the LLM would make that session impossible to export.
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def clean_text(value: str) -> str:
    return _NOT_XML.sub("", value)


def student_label(session: ExportSession) -> str:
    return session["student_name"] or session["student_email"]


def completed_local(session: ExportSession) -> datetime:
    """Completion time as Taipei wall-clock time, without tzinfo (Excel cannot hold one)."""
    return session["completed_at"].astimezone(_TAIPEI).replace(tzinfo=None)


async def fetch_export_sessions(
    conn: Any, class_id: uuid.UUID, session_ids: list[uuid.UUID]
) -> list[ExportSession] | None:
    """Completed sessions of the class's members, played after each joined.

    `session_ids` empty means every such session. Otherwise exactly those — and if
    even one of them is not visible through this class (someone else's student, played
    before joining, unfinished, or simply unknown) the result is None rather than the
    visible subset: a partial export would tell the caller which ids exist.

    The caller must already have established that the class is theirs to read.
    """
    wanted = list(dict.fromkeys(session_ids))  # de-duplicated, order kept
    rows = await conn.fetch(
        """
        SELECT gs.id, gs.difficulty, gs.chat_messages, gs.patient_record,
               -- Nullable in the schema; a row without it must not sink the whole export.
               COALESCE(gs.completed_at, gs.created_at) AS completed_at,
               u.id AS student_id, u.name AS student_name, u.email AS student_email,
               sc.id AS scenario_id, sc.patient_name, sc.patient_age, sc.patient_gender,
               sc.patient_diagnosis, sc.patient_medications, sc.patient_medical_history,
               sc.patient_allergies, sc.clinical_context,
               sr.overall_score, sr.level_label, sr.isbar_evaluation, sr.jse_evaluation
        FROM public.class_members cm
        JOIN public.users u ON u.id = cm.user_id
        JOIN public.game_sessions gs
            ON gs.user_id = cm.user_id
           AND gs.status = 'completed'
           AND gs.created_at >= cm.joined_at
        JOIN public.score_results sr ON sr.session_id = gs.id
        LEFT JOIN public.scenarios sc ON sc.session_id = gs.id
        WHERE cm.class_id = $1
          AND (cardinality($2::uuid[]) = 0 OR gs.id = ANY($2::uuid[]))
        ORDER BY u.name NULLS LAST, u.email, gs.completed_at
        """,
        class_id,
        wanted,
    )
    if wanted and len(rows) != len(wanted):
        return None

    family: dict[uuid.UUID, list[dict[str, str]]] = {}
    scenario_ids = [r["scenario_id"] for r in rows if r["scenario_id"] is not None]
    if scenario_ids:
        for fm in await conn.fetch(
            """
            SELECT scenario_id, name, relationship_role, emotional_state
            FROM public.family_members
            WHERE scenario_id = ANY($1::uuid[])
            ORDER BY scenario_id, member_index
            """,
            scenario_ids,
        ):
            family.setdefault(fm["scenario_id"], []).append(
                {
                    "name": fm["name"],
                    "relationship": fm["relationship_role"],
                    "emotional_state": fm["emotional_state"],
                }
            )

    return [
        ExportSession(
            session_id=str(r["id"]),
            student_id=str(r["student_id"]),
            student_name=r["student_name"],
            student_email=r["student_email"],
            difficulty=r["difficulty"],
            completed_at=r["completed_at"],
            chat_messages=r["chat_messages"] or [],
            patient_record=r["patient_record"],
            patient_name=r["patient_name"],
            patient_age=r["patient_age"],
            patient_gender=r["patient_gender"],
            patient_diagnosis=r["patient_diagnosis"],
            patient_medications=r["patient_medications"] or [],
            patient_medical_history=r["patient_medical_history"] or [],
            patient_allergies=r["patient_allergies"] or [],
            clinical_context=r["clinical_context"],
            family_members=family.get(r["scenario_id"], []),
            overall_score=r["overall_score"],
            level_label=r["level_label"],
            isbar_evaluation=r["isbar_evaluation"],
            jse_evaluation=r["jse_evaluation"],
        )
        for r in rows
    ]
