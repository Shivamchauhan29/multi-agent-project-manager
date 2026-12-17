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

## Hosted isolation

After setup, `.venv/bin/python -m backend.check_access` verified signed-out 401 responses and [both roles](access-20261217T073829226243Z.txt) through FastAPI and Supabase. Only Project A was visible, with four teams for the PM and Development for the member.

After two inconclusive removal attempts, `.venv/bin/python -m backend.check_access --revocation` [passed](access-20261217T075123239593Z.txt). The member saw no projects, teams or memberships after removal. Both project endpoints returned 404. Restoring the fixture returned only Project A and Development in the same session.

## Browser check

On 17 December the user confirmed completion of the same-tab PM sign-in, sign-out and member sign-in walkthrough. Screenshots were not supplied.

## Local retrieval simulation

The PGlite test in `web/tests/schema.test.mjs` used two synthetic 1024-dimensional unit vectors and a query identical to A. The generated pgvector SQL ranked A before B and dropped the table at commit. Separate validation checks rejected zero, short, NaN and infinite vectors. BGE-M3 encoding and hosted ranking remain pending.

## Cloudflare simulation

[Ten simulated attempts](cloudflare-simulated-20261217T080010296705Z.jsonl) matched six drafts and four clarifications across five cases per model. No live requests, agent dispatches or task writes occurred. The mock omitted usage. A separate simulated response with usage returned the expected 10 tokens.

Four tests passed with `.venv-cloudflare/bin/python -m unittest backend.cloudflare_tests`. They checked the endpoint, allowlist, timeout, missing credentials, exact messages, rejection of invalid output, mismatched item counts, timeouts, rate limiting and explicit recovery. See [commands](../../README.md#simulate-cloudflare-responses).

## Cloudflare account

The user ran `.venv/bin/python -m backend.connect_cloudflare` and reported a successful Workers AI catalog read. Both settings load in the isolated environment. The check requested no inference.

## Failure and recovery simulation

17 December 2026 · Five targeted tests passed. No live provider requests or model downloads.

| Simulated event | Observed result |
| --- | --- |
| Timeout, generic 429, malformed JSON, wrong item count | Distinct timeout, rate_limit, invalid_output and mismatch outcomes. A subsequent explicit request matched. |
| Temporary capacity limit (3040) | Manual retry guidance used the simulated eight-second Retry-After header. |
| Daily quota (3036) | Both error formats stopped the batch after the second request, with no draft and no automatic retry. Guidance indicated 05:30 IST. An explicit recovery request matched. |
| Missing BGE cache | Setup stopped before loading the encoder or writing SQL. A simulated cached encoder subsequently produced disposable SQL with offline mode enabled. |
| No Cloudflare credentials | Simulated PM and member sign-ins passed. API write-route check passed. |

Reproduce from the repository root:

```sh
.venv-cloudflare/bin/python -B -m unittest backend.cloudflare_tests.DiagnosticTests.test_daily_limit_stops_batch_until_explicit_restart backend.cloudflare_tests.DiagnosticTests.test_failures_are_single_attempts_and_recovery_is_explicit
env CLOUDFLARE_ACCOUNT_ID='' CLOUDFLARE_API_TOKEN='' .venv/bin/python -B -m unittest backend.tests.test_embeddings backend.tests.test_check_access.AccessCheckTests.test_both_logins_and_redacted_report backend.tests.test_api.ApiTests.test_post_routes
```

## Still open

The browser screenshot evidence is outstanding. BGE-M3 was deferred by user request. [Live diagnostics](live-review.md) ran for all ten cases. The [four-case retest](retest-v2.md) leaves C05 and C08 flagged. Human review is pending. Phase 2 is pending.
