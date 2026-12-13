## 1. Chat time

- [x] 1.1 Bubble time rounds down to whole seconds (test: 61.3 s → `01:01`).
- [x] 1.2 Nurse messages carry the seconds since the scene opened.

## 2. Group sentence

- [x] 2.1 Client sends one `nurse_message` with `targets`; `@全部` sends all four.
- [x] 2.2 Server records the sentence once; each target is read and replies in order.
- [x] 2.3 One failed reply does not stop the others and its reading does not count.
- [x] 2.4 Interjection checked only for a sentence to the patient alone; single `target` still accepted.
- [x] 2.5 "可複選" hint by the target buttons.

## 3. Scenario background

- [x] 3.1 Description built from the scenario, without names.
- [ ] 3.2 Two or three real images from the acceptance site compared with their scenarios.

## 4. Release

- [ ] 4.1 Review, CI, merge.
- [ ] 4.2 Acceptance site redeployed; one group sentence checked in the stored transcript.
- [ ] 4.3 Browser check by the owner (needs a login).
