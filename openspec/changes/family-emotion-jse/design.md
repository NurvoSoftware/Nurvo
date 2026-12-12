## Decisions

**The model reads behaviour; code decides the effect.** A small model can tell "names the emotion" from
"brushes it off"; asked "how much calmer is she now" it drifts, which is today's problem. So the model
returns three labels and a pure function turns them into a score change. Same behaviour, same result,
and every rule has a unit test.
*Rejected:* letting the role-playing model report its own mood (it plays and judges at once, and a
sentence addressed to the patient would never update the family); prompt-only rules (no state, nothing
to verify).

**Three factors, one point each, summed.** A sentence that shows two factors moves the score twice as
far as one that shows one, so there is a reason to practise complete empathy instead of repeating one
technique. A score with two points per level means a single factor is worth half a level: it helps, but
one sentence cannot fully calm an agitated relative. Positive and negative cancel ("I know you are
worried, but those are the rules" nets zero).
*Rejected:* direction only, ±1 level per sentence (the three factors stop mattering); negatives worth
double and "all three factors before the calmest level" (extra invented weights — can be added later);
an "ignored for N turns" counter (more state; not in the first version).

**Who is affected.** Coldness towards the patient upsets every relative watching. Empathy towards the
patient does not calm them: a relative's emotion only drops when the nurse answers that relative.

**The reading quotes the rubric.** Two models now look at empathy: this per-sentence reading and the
final grade. The reading's indicator text is copied from `SCORING_SYSTEM_PROMPT` and a test fails if any
line is no longer found there, so the two cannot drift apart silently. The reading never feeds the
grade — the researcher's prompt stays the only source of the JSE score.

**Failure is "no signal".** A timeout, bad JSON or an unknown label leaves the score where it is and
logs a warning; the conversation never fails because of the reading and never waits on it longer
than 8 s (HTTP timeout, a hard limit on the whole call, and no SDK retries). The trace marks a
failed reading as `reading=failed`, so it cannot be mistaken for a neutral sentence. Warnings
never include model output, which could echo the nurse's sentence.

**A sentence counts once its reply exists.** If the NPC reply fails, the nurse is told to try
again; the scores stay (or are put back) as they were so the resend is not counted twice.

**Timing.** For a sentence to the patient the reading runs concurrently with the patient's reply and is
applied before the interjection check. For a sentence to a family member it is applied first, so the
reply already reflects it.

**Off means unchanged.** State is an empty list when the switch is off; every new code path keys on the
list being non-empty, and the stored family prompt is never edited — the level is appended per call.

## Known limits

- Some deduction triggers describe the whole conversation ("only closed questions throughout", "pace
  too fast"). The reading gets the previous six messages as context, so these are approximate.
- The indicators are the researcher's behavioural version of the JSE-HP factors, not the scale's own
  self-report items.
- State is in memory like the rest of a live session; a backend restart loses it.
