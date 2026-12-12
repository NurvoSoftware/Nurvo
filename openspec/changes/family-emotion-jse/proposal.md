## Why

Whether a family member calms down is decided today by two sentences in the family prompt and the
model's mood: there is no state, so the same nurse behaviour calms the family in one run and not in the
next, and nothing can be tested or traced. It is also unrelated to the Jefferson empathy factors the
session is graded on, so a student who does what the rubric rewards may see no reaction.

## What Changes

- Each family member carries an **emotion score** (0–10; every 2 points is one of five intensity
  levels). It starts from the difficulty: easy 4, medium 6, hard 8.
- Every nurse sentence is **read against the researcher's JSE behaviour indicators** (the positive
  indicators and deduction triggers of the three factors, quoted verbatim from the scoring rubric).
  Each factor returns positive / negative / none.
- **The server, not the model, moves the score**: −1 per positive factor, +1 per negative factor,
  summed. Said to a family member, it moves that member. Said to the patient, a net-negative sentence
  moves all family members and a net-positive one moves nobody.
- The current level is appended to the family prompt whenever that member speaks (reply, interjection
  decision, idle speech) and sets how often they may interject.
- **Not changed**: the final ISBAR/JSE grade, the scoring prompt, the database, the WebSocket payload
  and the UI. Students never see the score. The reading is written to the backend log only.
- `FAMILY_EMOTION_ENABLED` (default on) switches the whole feature off; off is byte-for-byte today's
  behaviour.

## Capabilities

### New Capabilities
- `family-emotion`: per-family emotion state driven by JSE behaviour in the nurse's sentences.

## Impact

- Backend only: session model, scenario router, chat router, conversation engine, family and idle
  prompts, one new prompt, one new service, one env var.
- Cost/latency: one extra small-model call per nurse sentence. It runs alongside the patient's reply;
  a reply from a family member waits for it (about half a second).
- Research: the three factors weigh the same and the numbers (start scores, one point per factor, two
  points per level) are engineering choices, not part of the Jefferson scale — to be confirmed with the
  researcher. They live in one place.
