## 0. Prerequisite
- [x] 0.1 Merge `feat/role-system-phase1` (credits stay off); all tests green.

## 1. Clinical context in scenarios
- [x] 1.1 Test + model: `ClinicalContext` (ward, bed, hospital_day, scenario_title, event, event_time, vitals, findings) with range validation; required on `Scenario`.
- [x] 1.2 Scenario generation prompt asks for it, consistent with diagnosis and difficulty.
- [x] 1.3 Patient/family prompts receive the event; router passes it.
- [x] 1.4 PatientCard shows ward/bed, event and vitals (briefing + scene).

## 2. Record
- [x] 2.1 RecordView placeholder asks for ISBAR order (layout unchanged).

## 3. Scoring
- [x] 3.1 Tests: parse valid ISBAR/JSE JSON, recompute totals, reject out-of-range, hallucination flags kept.
- [x] 3.2 `prompts/scoring.py` = researcher's system prompt + 3-block user message.
- [x] 3.3 `scoring_engine.py`: temperature 0.15, `response_format=json_object`, new `ScoreResult` fields.

## 4. Persistence
- [x] 4.1 Migration `004_isbar_jse.sql` (+ dev compose mount).
- [x] 4.2 `persist.py` writes record text, clinical context, ISBAR/JSE/coaching; `/score/evaluate` awaits it.
- [x] 4.3 History/latest endpoints return new and legacy shapes.

## 5. Report UI
- [x] 5.1 RadarChart takes axes; IsbarCard; JSE card.
- [x] 5.2 Dashboard + HistoryDetail: new vs legacy layout; History list + LastRecordCard.
- [x] 5.3 Cookbook steps 4–5 text.

## 6. Expert handbook export
- [x] 6.1 Tests: authorisation (teacher own class post-join, admin any, others 404); document contents; hide-AI option.
- [x] 6.2 `services/handbook_export.py` (python-docx, 1208 layout) + route.
  Also `services/gradebook_export.py` (openpyxl) and a transcripts document — the export is a
  dropdown of three kinds on one route, `POST /classes/{id}/export`.
- [x] 6.3 TeacherClassView: select sessions, hide-AI toggle, download.

## 7. Home page
- [ ] 7.1 HomeView theory/ISBAR section.

## 8. Verify & document
- [ ] 8.1 Calibration script on the handbook's 3 cases (expected ISBAR 97/70/24, JSE 15/9/3).
- [ ] 8.2 sysdoc OVERVIEW/ARCHITECTURE/RUNBOOK.
