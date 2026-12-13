## 1. Background image
- [x] 1.1 Failing test, then `IMAGE_*` settings and the `gpt-image-2.6-flare` request (JPEG data URL).
- [x] 1.2 Docs that named DALL·E 3 (sysdoc, README, SPEC, CLAUDE.md, `.env.example`).
- [ ] 1.3 One real image generated on the acceptance site (size and time noted).

## 2. Vercel project
- [x] 2.1 `vercel.json` (two services, `/api` → backend, SPA fallback, nginx's security headers),
      `.vercelignore`, `nurvobackend/.python-version`.
- [x] 2.2 Project `nurvo-demo` created; preview build passes; pages, deep links and headers checked.
- [ ] 2.3 Database created, schema + migrations applied, three test accounts.
- [ ] 2.4 Settings: `JWT_SECRET_KEY` (done), `DATABASE_URL`, `OPENAI_API_KEY` (pasted by the owner).
- [ ] 2.5 Production deployment; `/api/health` answers.

## 3. Verify
- [ ] 3.1 Student account: a few minutes of a real game, early record submit, grade report.
- [ ] 3.2 Teacher account: class, invite code, grades, export. Admin account: role assignment.
- [ ] 3.3 Push-to-deploy from GitHub, or a note that deploys stay manual.
- [ ] 3.4 Old `nurvo-demo-cgust` project removed after 3.1–3.2 pass.
- [ ] 3.5 sysdoc (RUNBOOK section, ARCHITECTURE entry).
