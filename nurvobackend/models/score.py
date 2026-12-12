"""Scoring-related Pydantic models."""

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field


class DimensionScores(BaseModel):
    empathy: int
    guided_questioning: int
    family_calming: int
    info_gathering: int
    response_fluency: int


def legacy_dimensions(row: Mapping[str, Any]) -> DimensionScores | None:
    """The five pre-ISBAR scores from a score_results row; None for new-rubric rows."""
    if row["score_empathy"] is None:
        return None
    return DimensionScores(
        empathy=row["score_empathy"],
        guided_questioning=row["score_guided_questioning"],
        family_calming=row["score_family_calming"],
        info_gathering=row["score_info_gathering"],
        response_fluency=row["score_response_fluency"],
    )


class KeyMoment(BaseModel):
    elapsed_seconds: float
    message_id: str
    quality: str  # "good" | "needs_improvement"
    description: str


class SbarItem(BaseModel):
    rating: Literal["complete", "partial", "missing"]
    feedback: str


class SbarAnalysis(BaseModel):
    """SBAR review of the nurse's submitted patient record."""

    situation: SbarItem
    background: SbarItem
    assessment: SbarItem
    recommendation: SbarItem


class IsbarItem(BaseModel):
    score: int = Field(ge=0, le=20)
    evidence_quotes: list[str] = []
    missing_elements: list[str] = []
    feedback: str


class IsbarEvaluation(BaseModel):
    """ISBAR review of the nurse's record (researcher's rubric, 5 x 0-20)."""

    I: IsbarItem  # noqa: E741 — the rubric's own key names
    S: IsbarItem
    B: IsbarItem
    A: IsbarItem
    R: IsbarItem
    hallucination_flags: list[str] = []

    # Computed, never read from the model: an LLM's arithmetic is not a data point.
    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_score(self) -> int:
        return self.I.score + self.S.score + self.B.score + self.A.score + self.R.score


class JseItem(BaseModel):
    score: int = Field(ge=1, le=5)
    positive_quotes: list[str] = []
    negative_quotes: list[str] = []
    feedback: str


class JseEvaluation(BaseModel):
    """Jefferson empathy (JSE-HP core factors) judged from the dialogue, 3 x 1-5."""

    perspective_taking: JseItem
    compassionate_care: JseItem
    standing_in_shoes: JseItem

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_score(self) -> int:
        return (
            self.perspective_taking.score
            + self.compassionate_care.score
            + self.standing_in_shoes.score
        )


class CoachingSummary(BaseModel):
    strengths: str
    actionable_improvements: str


class ScoreResult(BaseModel):
    """One session's scorecard.

    New sessions carry isbar/jse/coaching and overall_score = ISBAR total. Sessions
    scored before the ISBAR change carry dimension_scores (and maybe sbar_analysis)
    instead; the frontend picks the layout by which one is present.
    """

    session_id: str
    overall_score: int
    level_label: str
    dimension_scores: DimensionScores | None = None
    strengths: list[str] = []
    improvements: list[str] = []
    key_moments: list[KeyMoment] = []
    sbar_analysis: SbarAnalysis | None = None
    isbar_evaluation: IsbarEvaluation | None = None
    jse_evaluation: JseEvaluation | None = None
    coaching_summary: CoachingSummary | None = None


class LatestRecord(BaseModel):
    """The player's most recent completed session, for review before the next run."""

    session_id: str
    difficulty: str
    completed_at: datetime
    overall_score: int
    level_label: str
    dimension_scores: DimensionScores | None = None
    improvements: list[str] = []
    sbar_analysis: SbarAnalysis | None = None
    isbar_evaluation: IsbarEvaluation | None = None
    jse_evaluation: JseEvaluation | None = None
    coaching_summary: CoachingSummary | None = None


class PatientRecord(BaseModel):
    session_id: str
    content: str
    submitted_at: datetime
    time_remaining_seconds: int
