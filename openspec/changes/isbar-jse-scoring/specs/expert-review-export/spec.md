## ADDED Requirements

### Requirement: Export the expert validity handbook
A teacher or admin SHALL be able to select completed sessions and download a Word handbook in the
1208 format: cover letter, expert details, Part A (rubric CVI table), one Part B block per session
(scenario facts, full dialogue, the nurse's record verbatim, AI score table with expert columns),
Part C and signature.

An admin may export any class, a teacher only their own; both reach only sessions completed after
the student joined that class. (Only the teacher's class page has the controls so far — for an
admin this is API-only.) At most 30 sessions go into one Word document.

Anonymised means the account: no student name or email, and cases ordered so the labels cannot be
matched against the roster. The record, the dialogue and the AI's quotes from them are verbatim,
so a name the student typed or spoke is kept.

#### Scenario: Teacher exports own students' sessions
- **WHEN** a teacher selects sessions their students completed after joining the class
- **THEN** a .docx downloads with one Part B block per session, players labelled 受測者 A, B, …

#### Scenario: Other sessions are refused
- **WHEN** the selection includes a session the teacher may not see
- **THEN** the request returns 404 and no document is produced

#### Scenario: Blind version
- **WHEN** "hide AI scores" is chosen
- **THEN** the AI score and AI reasoning cells are blank, the AI's fabricated-information warning
  is left out, and everything else is unchanged

#### Scenario: A session scored under the old rubric is refused
- **WHEN** the selection includes a session with no ISBAR or JSE evaluation
- **THEN** the request returns 400 naming those sessions (student and time), and no document is
  produced

### Requirement: Choose what to export from a dropdown
The class page SHALL offer the exports in one dropdown — gradebook (Excel), transcripts with the
nurse's record (Word), and the expert handbook (Word) — behind a single download button. All three
share the handbook's authorisation: own class for a teacher, any class for an admin, and only
sessions completed after the student joined.

#### Scenario: Gradebook for the whole class
- **WHEN** a teacher downloads the gradebook with no session ticked
- **THEN** an .xlsx downloads with one row per visible session: student name and email, completion
  time, difficulty, the five ISBAR scores, the three JSE scores, their totals and the overall score

#### Scenario: Gradebook keeps sessions scored under the old rubric
- **WHEN** the class has a session with no ISBAR or JSE evaluation
- **THEN** its row is still listed, with the ISBAR and JSE cells empty and the rubric marked 舊制

#### Scenario: Transcripts are named, not anonymised
- **WHEN** a teacher ticks sessions and downloads the transcripts
- **THEN** a .docx downloads with each session's dialogue and record under the student's real name,
  and no score table

#### Scenario: Word exports need a selection
- **WHEN** transcripts or the handbook is chosen and no session is ticked
- **THEN** the download button is disabled and a hint says to tick sessions first

#### Scenario: The blind option belongs to the handbook
- **WHEN** gradebook or transcripts is chosen
- **THEN** the "hide AI scores" checkbox is not shown and is not sent
