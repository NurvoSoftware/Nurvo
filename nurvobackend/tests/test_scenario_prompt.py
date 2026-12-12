"""Scenario prompt topic injection.

An assignment steers generation by a topic; the prompt must carry it when present
and be unchanged when absent (free practice).
"""

import unittest

from prompts.scenario_generation import build_scenario_generation_prompt


class ScenarioPromptTopicTest(unittest.TestCase):
    def test_topic_appears_in_prompt(self) -> None:
        prompt = build_scenario_generation_prompt("medium", "術後傷口疼痛的溝通")
        self.assertIn("術後傷口疼痛的溝通", prompt)
        self.assertIn("指定主題", prompt)

    def test_no_topic_leaves_prompt_topic_free(self) -> None:
        self.assertNotIn("指定主題", build_scenario_generation_prompt("medium"))

    def test_blank_topic_is_treated_as_none(self) -> None:
        self.assertNotIn("指定主題", build_scenario_generation_prompt("medium", "   "))

    def test_difficulty_still_applied_with_topic(self) -> None:
        prompt = build_scenario_generation_prompt("hard", "癌症疼痛")
        self.assertIn("困難", prompt)
        self.assertIn("癌症疼痛", prompt)


if __name__ == "__main__":
    unittest.main()
