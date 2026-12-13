## 1. Background image
- [x] 1.1 Failing test, then `IMAGE_*` settings and the `gpt-image-2.6-flare` request (JPEG data URL).
- [x] 1.2 Docs that named DALL·E 3 (sysdoc, README, SPEC, CLAUDE.md, `.env.example`).
- [x] 1.3 One real image generated on the acceptance site (7–10 s, 260–270 KB data URL).

## 2. Vercel project
- [x] 2.1 `vercel.json` (two services, `/api` → backend, SPA fallback, nginx's security headers),
      `.vercelignore`, `nurvobackend/.python-version`.
- [x] 2.2 Project `nurvo-demo` created; preview build passes; pages, deep links and headers checked.
- [x] 2.3 Database created, schema + migrations applied, three test accounts.
- [x] 2.4 Settings: `JWT_SECRET_KEY`, `DATABASE_URL`, `OPENAI_API_KEY` (pasted by the owner; Production only).
- [x] 2.5 Production deployment (https://nurvo-demo-chi.vercel.app); `/api/health` answers.

## 3. Verify
- [x] 3.1 Student account: two short real games through the API (hard, and an assignment), early record submit, grade report. Not done in a browser.
- [x] 3.2 Teacher account: class, invite code, grades, three exports. Admin account: role assignment. Through the API.
- [x] 3.3 Deploys stay manual: `vercel git connect` failed (Vercel GitHub app not on the organisation).
- [x] 3.4 Old `nurvo-demo-cgust` project removed; its `nurvo-demo.vercel.app` address now points at the new site.
- [x] 3.5 sysdoc (RUNBOOK section, ARCHITECTURE entry).
