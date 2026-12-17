# Pilot

[Resume development from the current checkpoint](PROJECT_STATUS.md)

Phase 1 of Multi Agent Project Manager. Next.js displays the projects and teams returned by FastAPI. Supabase Auth supplies the session and PostgreSQL enforces membership. The app has no approval, dispatch or task creation actions.

## Start locally

Use Python 3.12 and Node 22.14.0. Run these commands from the repository root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix web ci
```

For a self-contained demo, run `npm --prefix web run preview` and open `Pilot.html`. You can also run `npm --prefix web run demo` at http://127.0.0.1:3000. Both use the dashboard with sample data. Sign out between the two views. The demo cannot access Supabase.

For the real app, copy `backend/.env.example` to `backend/.env` and `web/.env.example` to `web/.env.local`. Fill in the same development Supabase URL and publishable key in both. Never enter a service role key. Leave the optional model settings empty.

1. In a fresh development Supabase project, create two confirmed Auth users with unique passwords. Use `pm@example.test` and `member@example.test`.
2. On macOS, run `python3 supabase/setup.py | pbcopy` and paste into the Supabase SQL editor for the development project. A fresh database gets [the migration](supabase/migrations/202612170001_project_context.sql), [the seed](supabase/seed.sql) and a summary of assigned teams. With all five tables present the script only requests an API schema refresh and shows the current assignments. A partial schema stops the script. The seed gives the PM all four teams and the member Development. No role selection is needed in Auth. Repeating the seed restores the sample memberships. Expect one organisation, two projects, four teams, two project memberships and one team membership.
3. Start each process in a separate terminal at the repository root.

```sh
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```sh
npm --prefix web run dev
```

Open http://127.0.0.1:3000. The PM should see all four teams in Project A. The member should see Development only. Neither user should see Project B. No AI provider is required for sign-in or the health check.

## Verify hosted access

After creating the two confirmed users and running the setup SQL, run this from the repo root on a computer with network access.

```sh
.venv/bin/python -m backend.check_access
```

Enter each test password at the hidden prompt. Do not put passwords in files, command arguments or chat. The checker uses the hosted project from `backend/.env`, runs FastAPI in process, and reads Supabase directly with each ordinary session. It signs out only its own sessions. No separate web server or admin key is required.

Expect 401 while signed out, four teams for the PM, Development alone for the member, and no access to B. Check the redacted result under `reports/phase-1/access-*.txt`. The browser and temporary membership removal checks remain separate.

## Verify locally

```sh
.venv/bin/python backend/app/settings.py
.venv/bin/python -m unittest discover -s backend/tests -v
npm --prefix web run test:db
npm --prefix web run test:ui
npm --prefix web run typecheck
npm --prefix web run build
curl -fsS http://127.0.0.1:8000/health
```

The last command requires the API server. The backend tests use a simulated Supabase HTTP transport. The database tests run the actual migration and seed in disposable PostgreSQL with pgvector and a simulated Auth schema. They restore revoked memberships and discard the database at exit. The UI tests use a local DOM. None of these tests contacts a hosted service.

See [the evidence](reports/phase-1/README.md), [checklist](docs/Phase_1_TODO.md), [requirements](docs/Pilot_PRD.md) and [synthetic cases](tests/fixtures/Phase_1_Prompts.json).
