# Pilot | Project checkpoint

Updated 17 December 2026 · Phase 1 · Supabase setup

**Resume here.** Hosted PM sign-in succeeded, then the first Supabase projects read returned HTTP 404. The signed-out FastAPI checks passed. The member was never reached. Both local URLs match the intended project. The first report omitted the provider error code, so the cause is unconfirmed. Avoid resetting accounts or changing RLS.

## Where we stopped

1. Confirm that `pm@example.test` and `member@example.test` exist in the same development project. The PM login already worked.
2. Run `python3 supabase/setup.py | pbcopy` from the repo and execute the clipboard in the development project's SQL Editor. The updated script initializes a fresh schema, stops if partial, and requests an API schema reload without modifying memberships when all five tables exist. Only run `supabase/seed.sql` if the matching development schema needs the sample memberships restored.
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
- 14 Python tests (including 6 simulated access checks), 6 database tests and 4 UI tests passed locally. TypeScript and the production build passed. The combined SQL was tested in PGlite with simulated Auth users. It returned four teams for the PM and one for the member. It stopped for missing users or a partial schema and preserved revoked access on rerun.
- Hosted SQL execution, the member login and live access isolation are unverified. This environment previously blocked local ports and outbound Supabase access. Cloudflare credentials and the pinned BGE-M3 model cache are still pending.

## Decisions to retain

Pilot turns a request or transcript into a versioned PRD. The PM decides which teams receive each approved version. Team agents create high-level tasks and report back. People pick up their own work. Keep local development free of paid fallback and deployment.

Use Next.js, Python FastAPI, Supabase Auth and Postgres with pgvector. Embeddings stay local with BGE-M3. Cloudflare Workers AI is planned for GPT-OSS 120B (Head) and 20B (teams). Read the current PRD and checklist before changing scope.

## References

[Setup](README.md) · [Requirements](docs/Pilot_PRD.md) · [Checklist](docs/Phase_1_TODO.md) · [Evidence](reports/phase-1/README.md) · [Prompt cases](tests/fixtures/Phase_1_Prompts.json)
