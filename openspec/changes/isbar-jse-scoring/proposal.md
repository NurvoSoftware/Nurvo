## Why

A nursing-education thesis (with 雅雯) will validate Nurvo's AI grading against clinical experts. The
agreed rubric is **ISBAR handover (5 × 20 = 100)** for the nurse's written record and the three core
**Jefferson empathy (JSE-HP) factors (3 × 1–5 = 15)** for the conversation, with verbatim evidence
quotes and an anti-hallucination rule. Today Nurvo grades five unrelated dimensions, the record is
never saved, and the generated scenario has no bed number or vital signs — so every student would
fail I and A or be flagged for "fabricating" values. The expert handbook is assembled by hand.

## What Changes

- **Scenario**: generation also produces ward/bed, admission day, the triggering event and its time,
  vital signs (T/P/R/BP/SpO2) and key findings; shown on the patient card; patient/family NPCs know
  the event so the conversation stays consistent.
- **Record**: still one free-text box; the placeholder asks for I→S→B→A→R order. The text is now
  persisted.
- **BREAKING — scoring**: the five-dimension score is replaced by the supplied ISBAR + JSE system
  prompt (temperature 0.15, JSON mode). Totals are recomputed server-side. `overall_score` stores the
  ISBAR total so class leaderboards and assignment completion keep working. Old sessions keep
  rendering with their original scorecard.
- **Report UI**: ISBAR card (score, quotes, missing elements, feedback, hallucination flags) and a
  three-axis JSE radar; legacy layout for old sessions.
- **Expert handbook export**: a teacher (own class, post-join sessions) or admin selects completed
  sessions and downloads the 1208-format Word handbook; option to blank the AI columns for blind
  review. Players are anonymised as 受測者 A/B/C.
- **Home page**: theory/ISBAR introduction text supplied by the researcher.
- Prerequisite (done): role system merged into this branch for teacher/admin gating.

## Capabilities

### New Capabilities
- `scoring`: dual-track ISBAR + JSE grading of a completed session.
- `expert-review-export`: Word handbook generation for expert validity review.

## Impact

- DB: migration `004_isbar_jse.sql` (new JSONB columns; legacy score columns nullable;
  `game_sessions.patient_record`; `scenarios.clinical_context`). Must run before deploying.
- Backend: scenario model/prompt, scoring prompt/engine, persist, history, new export route,
  `python-docx` dependency.
- Frontend: PatientCard, RecordView placeholder, Dashboard/History views, LastRecordCard, Cookbook
  text, TeacherClassView export, HomeView.
- Customer: 長庚科大 uses the same build — grading change and higher scoring-output tokens must be
  announced before release.
