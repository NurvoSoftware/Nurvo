"""Clinical context: the bed number, event and vital signs the ISBAR rubric checks.

Without these in the scenario, I (identification) and A (assessment) cannot be
answered from anything the student saw, so every record would either lose those
points or be flagged as fabricated.
"""

import unittest

from pydantic import ValidationError

from models.scenario import ClinicalContext, VitalSigns
from prompts.family_conversation import build_family_prompt
from prompts.patient_conversation import build_patient_prompt
from prompts.scenario_generation import build_scenario_generation_prompt


def _vitals(**overrides: float) -> dict:
    base = {
        "temperature_c": 36.8,
        "heart_rate": 116,
        "respiratory_rate": 22,
        "systolic_bp": 92,
        "diastolic_bp": 58,
        "spo2": 95,
    }
    return {**base, **overrides}


def _context(**overrides: object) -> dict:
    base = {
        "scenario_title": "術後急性出血與家屬焦慮",
        "ward": "7B",
        "bed": "12-2",
        "hospital_day": "左膝人工關節置換術後第 1 天",
        "event": "下床如廁返回後左膝傷口劇烈脹痛、頭暈冒冷汗，繃帶滲血",
        "event_time": "30 分鐘前",
        "vital_signs": _vitals(),
        "key_findings": ["Hemovac 30 分鐘引流鮮紅色血液 180 mL"],
    }
    return {**base, **overrides}


class ClinicalContextModelTest(unittest.TestCase):
    def test_valid_context_parses(self) -> None:
        ctx = ClinicalContext(**_context())
        self.assertEqual(ctx.bed, "12-2")
        self.assertEqual(ctx.vital_signs.spo2, 95)

    def test_impossible_vital_signs_are_rejected(self) -> None:
        for field, value in [
            ("spo2", 120),
            ("heart_rate", 0),
            ("temperature_c", 45.0),
            ("systolic_bp", 400),
        ]:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                VitalSigns(**_vitals(**{field: value}))

    def test_bed_is_required(self) -> None:
        data = _context()
        del data["bed"]
        with self.assertRaises(ValidationError):
            ClinicalContext(**data)


class ClinicalContextPromptTest(unittest.TestCase):
    def test_generation_prompt_asks_for_clinical_context(self) -> None:
        prompt = build_scenario_generation_prompt("medium")
        for key in ('"clinical_context"', '"vital_signs"', '"bed"', '"event_time"', '"spo2"'):
            self.assertIn(key, prompt)

    def test_patient_knows_what_just_happened(self) -> None:
        prompt = build_patient_prompt(
            name="陳志明",
            age=68,
            gender="男",
            diagnosis="左膝 TKA 術後",
            pain_location="左膝",
            pain_severity=8,
            pain_type="脹痛",
            pain_duration="30 分鐘",
            onset="下床後",
            aggravating_factors=[],
            relieving_factors=[],
            associated_symptoms=[],
            event="下床如廁返回後傷口滲血、頭暈",
            event_time="30 分鐘前",
        )
        self.assertIn("下床如廁返回後傷口滲血、頭暈", prompt)
        self.assertIn("30 分鐘前", prompt)

    def test_family_knows_what_just_happened(self) -> None:
        prompt = build_family_prompt(
            family_name="陳太太",
            gender="女",
            relationship="配偶",
            personality="焦慮",
            emotional_state="非常焦急",
            patient_name="陳志明",
            interjection_triggers=[],
            event="下床如廁返回後傷口滲血、頭暈",
            event_time="30 分鐘前",
        )
        self.assertIn("下床如廁返回後傷口滲血、頭暈", prompt)


if __name__ == "__main__":
    unittest.main()
