## Why

Playing the acceptance site in a browser on 2026-12-14 showed three problems:

- Chat times read `01:1.2999999999999972` for replies (seconds were not rounded down) and
  `00:00` for every nurse message (the client stamped 0).
- Saying one sentence to several people (a deliberate group-chat feature) sent it once per person,
  so the transcript, exports and grader saw it N times.
- The background image came from one fixed description ("an elderly patient and three relatives"),
  unrelated to the scenario being played.

## What Changes

- Chat bubbles show whole seconds; the nurse's own messages carry the seconds since the scene opened.
- `nurse_message` carries a `targets` list. The server records the sentence once; each target, in
  the order patient → relative 1–3, is read for family emotion and replies, seeing earlier replies.
  A failed reply affects only that person. Interjections are checked only for a sentence to the
  patient alone. A single `target` is still accepted.
- The target buttons say they can be combined.
- The background description is built from the scenario: patient age, gender, diagnosis and current
  event; each relative's gender, relationship and mood. No names; no text, wounds or blood.

## Not changed

How family emotion is computed (still one reading per addressed person), image cost and timing,
records already stored.
