"""The background image description is built from the scenario being played."""

import unittest

from prompts.background_image import build_background_image_prompt
from tests.test_no_credits import _scenario


def _prompt_for(**patient_changes) -> str:
    scenario = _scenario()
    scenario = scenario.model_copy(
        update={"patient_profile": scenario.patient_profile.model_copy(update=patient_changes)}
    )
    return build_background_image_prompt(scenario)


class BackgroundImagePromptTest(unittest.TestCase):
    def test_patient_age_and_gender_come_from_the_scenario(self) -> None:
        self.assertIn("72-year-old man", _prompt_for())
        self.assertIn("45-year-old woman", _prompt_for(name="林女士", age=45, gender="女"))

    def test_diagnosis_and_current_event_are_described(self) -> None:
        prompt = _prompt_for()
        self.assertIn("術後疼痛", prompt)
        self.assertIn("翻身後傷口疼痛加劇", prompt)

    def test_each_relative_appears_with_gender_relationship_and_emotion(self) -> None:
        prompt = _prompt_for()
        self.assertIn("exactly three family members", prompt)
        for line in ("a woman, the patient's 配偶", "a man, the patient's 兒子", "a woman, the patient's 女兒"):
            self.assertIn(line, prompt)
        self.assertEqual(prompt.count("looking 擔心"), 3)

    def test_names_are_left_out(self) -> None:
        # The model cannot draw a name; it could only write it into the picture.
        prompt = _prompt_for()
        for name in ("王先生", "王太太", "王小明", "王小美"):
            self.assertNotIn(name, prompt)

    def test_a_name_inside_the_event_text_is_left_out(self) -> None:
        scenario = _scenario()
        scenario = scenario.model_copy(update={"clinical_context": scenario.clinical_context.model_copy(
            update={"event": "王先生翻身後傷口疼痛加劇，王太太很著急"})})
        prompt = build_background_image_prompt(scenario)
        self.assertNotIn("王先生", prompt)
        self.assertNotIn("王太太", prompt)
        self.assertIn("翻身後傷口疼痛加劇", prompt)

    def test_no_text_and_no_wounds_are_asked_for(self) -> None:
        prompt = _prompt_for()
        self.assertIn("No text", prompt)
        self.assertIn("no visible wounds", prompt)


if __name__ == "__main__":
    unittest.main()
