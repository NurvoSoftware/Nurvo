## 1. Rules (no model call)
- [ ] 1.1 Tests + code: start scores, score → level, factor sum, who is affected, clamping, interjection gap.
- [ ] 1.2 Session model carries the scores; scenario router sets them from the difficulty; `FAMILY_EMOTION_ENABLED`.

## 2. Reading
- [ ] 2.1 Reading prompt quoting the rubric indicators; test that every quoted line is in the scoring prompt.
- [ ] 2.2 `judge_nurse_message`: small model, temperature 0, JSON; failure → no signal.

## 3. Into the conversation
- [ ] 3.1 Level block appended to the family prompt for replies, interjection decisions and idle speech.
- [ ] 3.2 Interjection gap by level; level 1 skips the decision call.
- [ ] 3.3 Chat router: read each nurse sentence, apply, log the trace; concurrent with the patient's reply.

## 4. Verify
- [ ] 4.1 Reading checked on example sentences against the real model.
- [ ] 4.2 One real hard-difficulty game; trace handed to the user.
- [ ] 4.3 sysdoc (OVERVIEW, ARCHITECTURE, RUNBOOK).
