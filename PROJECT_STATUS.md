# Pilot | Project checkpoint

Updated 17 December 2026 · Phase 1 · Supabase setup

**Resume here.** Confirm whether the two Auth accounts exist and whether the hosted database has been initialized. No hosted results have been recorded. Skip steps already completed. Do not recreate the repo, provider settings or users.

## Where we stopped

1. Use a fresh development Supabase project. Create confirmed Auth users `pm@example.test` and `member@example.test` if missing. Only email and password are needed. Project roles come from the membership tables.
2. For a fresh database, run `python3 supabase/setup.py | pbcopy` from the repo on macOS. Paste into the project's SQL Editor and run once. The script includes the migration, seed and a summary. If the schema already exists, verify it first. Use `supabase/seed.sql` alone if the matching development schema only needs the sample memberships.
3. Once the SQL summary shows the right assignments, run `.venv/bin/python -m backend.check_access` in the repo. Enter both passwords locally. Check the newest redacted report in reports/phase-1/ before repeating the test. This verifies hosted Supabase with FastAPI running in process.
4. Follow README.md to start FastAPI and Next.js using Node 22.14.0 and Python 3.12. Check each sign-in through the real app and ordinary user-scoped Supabase reads. Check logout and revoked membership, then restore the test fixture. Save redacted results in reports/phase-1/.
5. Continue the Phase 1 checklist. Keep the local BGE-M3 test and ten Cloudflare diagnostics separate from the app. No live agent dispatch or task creation in this phase.

| Test account | Project A | Project B |
| --- | --- | --- |
| pm@example.test | pm · Design, Development, Social Media, Testing | Hidden |
| member@example.test | member · Development only | Hidden |

## What is verified

- Repository [Shivamchauhan29/multi-agent-project-manager](https://github.com/Shivamchauhan29/multi-agent-project-manager), branch main. Foundation commit 89f66f8 matched the locally recorded origin/main. Check Git for newer commits and push status.
- Working code includes Next.js sign-in and dashboard, FastAPI health, profile and project reads, Supabase user-scoped queries, row policies, pgvector, seed data and an offline demo. The two local environment files are populated and ignored by Git. A fresh clone needs its own settings.
- 13 Python tests (including 5 simulated access checks), 5 database tests and 4 UI tests passed locally. TypeScript and the production build passed. The combined SQL was tested in PGlite with simulated Auth users. It returned four teams for the PM and one for the member. It stopped for missing users and on a second run.
- Hosted connectivity, account creation, hosted SQL execution and live login are unverified. This environment previously blocked local ports and outbound Supabase access. Cloudflare credentials and the pinned BGE-M3 model cache are still pending.

## Decisions to retain

Pilot turns a request or transcript into a versioned PRD. The PM decides which teams receive each approved version. Team agents create high-level tasks and report back. People pick up their own work. Keep local development free of paid fallback and deployment.

Use Next.js, Python FastAPI, Supabase Auth and Postgres with pgvector. Embeddings stay local with BGE-M3. Cloudflare Workers AI is planned for GPT-OSS 120B (Head) and 20B (teams). Read the current PRD and checklist before changing scope.

## References

[Setup](README.md) · [Requirements](docs/Pilot_PRD.md) · [Checklist](docs/Phase_1_TODO.md) · [Evidence](reports/phase-1/README.md) · [Prompt cases](tests/fixtures/Phase_1_Prompts.json)
