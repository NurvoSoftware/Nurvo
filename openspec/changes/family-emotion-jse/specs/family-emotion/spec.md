## ADDED Requirements

### Requirement: Family members carry an emotion score
Each family member in a live session SHALL have an emotion score from 0 to 10, starting at 4 (easy),
6 (medium) or 8 (hard), mapped to an intensity level 1–5 (0–2 → 1, 3–4 → 2, 5–6 → 3, 7–8 → 4, 9–10 → 5).

#### Scenario: Start score follows the difficulty
- **WHEN** a hard scenario is generated
- **THEN** all three family members start at score 8, level 4

#### Scenario: Assignment difficulty is used
- **WHEN** a scenario is generated for an assignment whose difficulty is easy
- **THEN** the family members start at score 4

### Requirement: Nurse sentences move the score by JSE behaviour
Every nurse sentence SHALL be read on the three JSE factors (perspective taking, compassionate care,
standing in the patient's shoes) as positive, negative or none, using the indicators quoted from the
scoring rubric. The score change SHALL be computed by the server: −1 per positive factor, +1 per
negative factor.

#### Scenario: Two positive factors to a family member
- **WHEN** a sentence to family member 1 is read as positive on two factors
- **THEN** that member's score drops by 2 and the other members are unchanged

#### Scenario: Positive and negative cancel
- **WHEN** a sentence is read as positive on one factor and negative on another
- **THEN** no score changes

#### Scenario: Coldness to the patient upsets everyone
- **WHEN** a sentence to the patient is read as negative on one factor
- **THEN** every family member's score rises by 1

#### Scenario: Empathy to the patient does not calm the family
- **WHEN** a sentence to the patient is read as positive
- **THEN** no family score changes

#### Scenario: Score stays in range
- **WHEN** a change would take a score below 0 or above 10
- **THEN** the score is clamped to 0 or 10

#### Scenario: A failed reading changes nothing
- **WHEN** the reading call times out or returns something that is not the expected JSON
- **THEN** no score changes, a warning is logged and the NPC still replies

### Requirement: The level shapes how the family speaks
The family member's current level SHALL be appended to their prompt for replies, interjection
decisions and idle speech, and SHALL set the minimum number of nurse sentences between interjections:
level 1 never interjects, level 2 after 3, level 3 after 2, levels 4–5 after 1.

The candidate SHALL be the first relative in round-robin order whose own gap has passed, so a
relative who must still wait does not delay one who need not.

#### Scenario: A calm relative does not interject
- **WHEN** the next interjection candidate is at level 1
- **THEN** no interjection decision call is made for them

#### Scenario: A calm relative does not hold back an agitated one
- **WHEN** the next relative in turn is at level 1 or 2 and a later one is at level 4 or 5
- **THEN** the agitated relative is the candidate after one nurse sentence

### Requirement: Grading and the student's view are untouched
The emotion score SHALL NOT be sent to the client, stored in the database or used in the ISBAR/JSE
grade.

#### Scenario: Switch off
- **WHEN** `FAMILY_EMOTION_ENABLED` is false
- **THEN** no reading call is made and the prompts sent to the model are identical to before this change
