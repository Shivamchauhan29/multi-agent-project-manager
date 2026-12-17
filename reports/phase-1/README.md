# Phase 1 local checks · 17 December 2026

## P1-01

[Startup commands and pinned dependencies](../../README.md#start-locally)

- Next.js production build succeeded. The generated home page contained the sign-in form. The standalone React preview opened with both demo roles.
- FastAPI TestClient started the app with blank provider configuration. GET /health returned HTTP 200 and `{"status":"ok"}`. The test fails on any outgoing provider request.
- Uvicorn reached application startup. The workspace denied binding to a local port. An HTTP smoke test with both running servers remains open.

## Local checks for P1-02 through P1-06

[Reproduce the checks](../../README.md#verify)

| Check | Local result |
| --- | --- |
| FastAPI with simulated Auth and PostgREST | 8 tests passed. Missing or invalid sessions returned 401. Project B and unknown IDs returned the same 404. |
| Hosted checker with simulated sessions | 6 tests passed. Checked redacted 404 diagnostics. Detected extra teams and a leaked project, rejected an unexpected login destination, checked redaction and signed out test sessions. |
| PostgreSQL in PGlite | 6 tests passed. The migration installed pgvector. SQL Editor retries preserve revoked memberships. Two seed runs produced 1 organisation, 2 projects, 4 teams, 2 project memberships and 1 team membership. |
| React with synthetic identities | 4 tests passed. Logout cleared previous results. A delayed PM response could not overwrite the member view. Empty state and outage recovery passed. |
| TypeScript and Next.js | Type check and production build passed. |

| Identity | Visible projects | Visible teams | After removal |
| --- | --- | --- | --- |
| PM | A | Design, Development, Social Media, Testing | No projects or teams |
| Member | A | Development | No projects or teams |

The database checks simulated Auth IDs and exercised real row policies. The API checks used simulated upstream responses. Both removed memberships were restored in the database test. The web app has no task or approval actions.

## Still open

Both Supabase settings are present locally. The [first hosted run](access-20261217T072459354151Z.txt) passed signed-out checks and PM authentication, then stopped on HTTP 404 reading projects. No member result was recorded. The provider code was unavailable in that run. Cloudflare settings, BGE revision and cache location are still missing. Verify the hosted project with ordinary Auth sessions before signing off access. No live embeddings, Cloudflare calls, or human model reviews have been performed. Phase 2 is pending.
