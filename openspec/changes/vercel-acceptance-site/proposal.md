## Why

There is no public address where the customer can log in and check the real product. The only hosted
site is a separate frontend-only copy with fake data (`nurvo-demo-cgust`, last synced 2026-11-04),
which shows screens but not the AI behaviour, grading or class data. Separately, the background image
has been failing silently since OpenAI retired DALL·E 3 on 2026-05-12.

## What Changes

- **Background image** moves to `gpt-image-2.6-flare`. Settings are renamed `IMAGE_*` (the old
  `DALLE_*` values are rejected by GPT image models, so leftovers must not be picked up). The model
  returns the image itself, so the poll endpoint now answers with a compressed-JPEG data URL.
- **Acceptance site on Vercel** (project `nurvo-demo`, free plan): this repository's frontend and
  backend as two services of one project, so the SPA keeps calling same-origin `/api` for HTTP and
  WebSocket. A new empty Postgres (Neon, via the Vercel Marketplace) with three test accounts
  (admin / teacher / student, random passwords).
- AI scope on that site: text models and the background image. No voice (no ElevenLabs keys) and no
  Google login (no OAuth client) — both stay off until their settings are added; no code change needed.
- The old fake-data site is removed once the new one is confirmed working.
- **Not changed**: application code other than the image call, the Docker deployment, the database
  schema, game length.

## Capabilities

### Modified Capabilities
- Background image generation: different model, different settings names, data URL instead of a hosted URL.

### New Capabilities
- A second, hosted deployment target for acceptance checks.

## Impact

- **Not a production target.** In-progress games live in process memory; Vercel may start a second
  instance or recycle one, and a WebSocket is closed at the function time limit (300 s on the free
  plan). Fine for a few people checking features, not for a class. Moving live sessions to a shared
  store is a separate change.
- The free plan is for non-commercial use — short acceptance only.
- Cost: real OpenAI usage on the customer's key holder's account; access is limited to the test
  accounts because there is no public registration and Google login is off.
- Backend dependencies are unpinned, so Vercel installs newer versions than the local environment.
