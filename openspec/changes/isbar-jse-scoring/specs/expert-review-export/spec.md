## ADDED Requirements

### Requirement: Export the expert validity handbook
A teacher or admin SHALL be able to select completed sessions and download a Word handbook in the
1208 format: cover letter, expert details, Part A (rubric CVI table), one Part B block per session
(scenario facts, full dialogue, the nurse's record verbatim, AI score table with expert columns),
Part C and signature.

#### Scenario: Teacher exports own students' sessions
- **WHEN** a teacher selects sessions their students completed after joining the class
- **THEN** a .docx downloads with one Part B block per session, players labelled 受測者 A, B, …

#### Scenario: Other sessions are refused
- **WHEN** the selection includes a session the teacher may not see
- **THEN** the request returns 404 and no document is produced

#### Scenario: Blind version
- **WHEN** "hide AI scores" is chosen
- **THEN** the AI score and AI reasoning cells are blank and everything else is unchanged
