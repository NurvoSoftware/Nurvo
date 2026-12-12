## ADDED Requirements

### Requirement: Dual-track ISBAR and JSE grading
A completed session SHALL be graded on ISBAR (I, S, B, A, R each 0–20, total 0–100, from the nurse's
record) and JSE (perspective taking, compassionate care, standing in the patient's shoes each 1–5,
total 3–15, from the conversation), each item with evidence quotes and feedback.

#### Scenario: Totals are computed by the server
- **WHEN** the model returns item scores and a total that does not match their sum
- **THEN** the stored and returned totals equal the sum of the item scores

#### Scenario: Out-of-range output is rejected
- **WHEN** the model returns an ISBAR item above 20 or a JSE item outside 1–5
- **THEN** scoring fails with 502 and nothing is persisted

#### Scenario: Fabricated information is flagged
- **WHEN** the record contains a value present in neither the scenario nor the conversation
- **THEN** it appears in `hallucination_flags` and the report shows a warning

### Requirement: Scenario carries the data the rubric checks
Every generated scenario SHALL include ward, bed, hospital day, the triggering event and its time,
vital signs and key findings, and the patient card SHALL display them.

#### Scenario: Patient card shows bed and vitals
- **WHEN** a student opens the briefing for a new scenario
- **THEN** the patient card shows ward/bed, the event and T/P/R/BP/SpO2

### Requirement: Record and scores are persisted
The submitted record text, clinical context and both evaluations SHALL be stored with the session.

#### Scenario: Legacy sessions still render
- **WHEN** a session scored before this change is opened in history
- **THEN** it renders with the original five-dimension layout
