"""Description of the scene background, built from the scenario being played.

Only what can be seen goes in: age, gender, condition, who the relatives are and how they
feel. Names stay out — the model cannot draw a name, it could only write it into the picture.
"""

from models.scenario import Scenario, _normalize_gender

_PERSON = {"male": "man", "female": "woman"}


def _person(gender: str) -> str:
    return _PERSON.get(_normalize_gender(gender) or "", "person")


def _without_names(text: str, scenario: Scenario) -> str:
    names = [scenario.patient_profile.name, *(member.name for member in scenario.family_members)]
    for name in sorted(names, key=len, reverse=True):  # longest first: 王小明 before 王小
        if name.strip():
            text = text.replace(name, "")
    return text


def build_background_image_prompt(scenario: Scenario) -> str:
    patient = scenario.patient_profile
    context = scenario.clinical_context
    relatives = "\n".join(
        f"- a {_person(member.gender)}, the patient's {member.relationship}, "
        f"looking {member.emotional_state}"
        for member in scenario.family_members
    )
    return (
        "A realistic, warm hospital ward interior in Taiwan. Photorealistic cinematic wide-angle shot.\n"
        f"In the hospital bed: a {patient.age}-year-old {_person(patient.gender)} wearing a light hospital gown, "
        f"admitted for {_without_names(patient.diagnosis, scenario)}. "
        f"Right now: {_without_names(context.event, scenario)}. "
        "Show this only through posture and facial expression.\n"
        f"Around the bedside, exactly three family members, some standing and some seated:\n{relatives}\n"
        "Medical equipment nearby, soft natural light through a large window, pale blue walls, "
        "curtains partially drawn.\n"
        "Keep it calm and non-graphic: no visible wounds, no blood, no medical procedures. "
        "No text, no labels, no name tags, no watermarks, no captions."
    )
