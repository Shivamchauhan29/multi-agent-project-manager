# Pilot

[Next TODOs](docs/NEXT_TODO.md) · [Project checkpoint](PROJECT_STATUS.md)

## Team tasks

The PM dashboard opens on Team tasks. Enter a request and choose Plan team tasks. The Head Agent uses GPT-OSS 120B to suggest team assignments, deliverables and completion checks. Review the editable tasks, reassign or add work, and deselect anything outside scope. Create the selected tasks to publish them directly to team queues. A PRD is optional. Selecting an agent filters the queue. Members see only tasks for their teams. The board refreshes every 15 seconds while visible and when the window regains focus.

Generation uses the [isolated SDK](#simulate-cloudflare-responses) and [Cloudflare credentials](#live-cloudflare-diagnostics). Supabase stores task batches and team tasks. FastAPI uses the signed-in session for reads and for atomic publication through publish_task_batch. The PM request stays private. Team members receive their own task details. Task publication does not run autonomous agents.

### Work and review

A team member picks up an unassigned task, reports any blocker with a reason and submits the work for review. Use Ask PM or Reply to keep discussion on the task. Open Activity for timestamps and authors. The PM can request changes, mark reviewed work done or reopen it with a reason. Return to queue releases an assignment. The Head Agent map shows completion and blockers from task records without additional model calls.

### Supabase task storage

After the project setup SQL, run `supabase/migrations/202612170002_team_tasks.sql` in the same development project's SQL Editor. For an existing SQLite installation, stop local task writes and use `python3 supabase/setup_tasks.py | pbcopy` instead. Run that complete clipboard in SQL Editor. It includes the migration and private local task data. Keep the generated SQL out of Git. Verify the returned counts before resuming.

For a new project, apply `supabase/migrations/20261217102302_task_workflow.sql` after creating the task tables. Existing tasks start unassigned in To do.

The original PM can read the private batch while still a project PM. Team members read tasks through the current teams policy. Each batch commits as one transaction. Reusing a request ID with identical content returns the existing batch. Different content conflicts. The old SQLite file remains a backup for imported tasks and stores optional PRD history.

## Optional PRD studio

Open PRD studio to draft and review a longer product requirements document. Paste a brief or use the sample, then choose Generate PRD. Each generation sends the brief and project team names to GPT-OSS 120B through Workers AI. Editing, comparing and recording decisions use no model calls.

Open a team card to inspect every proposed task and its requirement reference. Resolve open questions in the brief and generate a revision. Review the source before approving selected team scopes. The history menu retains each draft and decision as a separate snapshot. A decision only records the reviewed scope. Task dispatch and team execution are future work.

The local API stores private history by PM and project in Git-ignored `reports/private/reviews.sqlite3`. Run from the repository root. Supabase authenticates each request and supplies current project membership. History stays on this API host.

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

### Check membership removal and restoration

Run `.venv/bin/python -m backend.check_access --revocation` with the development SQL Editor open. Enter the member password locally. The checker verifies the baseline and prints two SQL blocks in sequence. Run each in a separate query. Press Enter after each query succeeds. The checker reads Supabase directly to verify removal. The first removes the sample member from Project A and the second restores Development access. The checker tests both transitions with the same session. If interrupted after removal, run [restore_member.sql](supabase/restore_member.sql) in the same project.

## Offline retrieval diagnostic

The optional diagnostic uses Python 3.12 and CPU inference. Install the model dependencies only on the machine that will cache the model. From the repository root, set up the pinned revision with the following commands when disk space permits.

```sh
.venv/bin/python -m pip install --no-cache-dir sentence-transformers==5.1.2 transformers==4.57.3 torch==2.9.1 sentencepiece==0.2.1
export BGE_REVISION=5617a9f61b028005a4858fdac845db406aefb181
export BGE_CACHE_DIR="$PWD/reports/private/bge-m3"
.venv/bin/hf download BAAI/bge-m3 --revision "$BGE_REVISION" --local-dir "$BGE_CACHE_DIR/$BGE_REVISION" --include '*.json' '1_Pooling/config.json' sentencepiece.bpe.model pytorch_model.bin
```

Disconnect networking and run `.venv/bin/python -m backend.check_embeddings` in the same terminal. Save the printed timings, dimensions and peak memory. Reconnect for Supabase and run the complete generated `reports/private/embedding-check.sql` in the development SQL Editor. Expect ranked_ids {A,B} and passed true. Record query_ms. The transaction drops the temporary vector table at commit. Keep the SQL and model cache in the ignored directory.

## Simulate Cloudflare responses

Use a separate Python 3.12 environment for the Agents SDK. Run the first two commands once.

```sh
python3.12 -m venv .venv-cloudflare
.venv-cloudflare/bin/python -m pip install -r backend/requirements-cloudflare.txt
.venv-cloudflare/bin/python -m unittest backend.cloudflare_tests
.venv-cloudflare/bin/python -m backend.check_cloudflare
```

The simulation command always uses an HTTP mock with synthetic credentials. It sends each shared instruction and prompt through the Chat Completions adapter and receives a canned reply from `tests/fixtures/cloudflare_simulated.json`. Pydantic validates the reply before the checker compares kind and item count locally. Each run writes a new `reports/phase-1/cloudflare-simulated-*.jsonl` file. A mismatch or invalid response causes a nonzero exit. Timings reflect local execution. Live output quality still requires human review.

## Live Cloudflare diagnostics

Run `.venv/bin/python -m backend.connect_cloudflare` once to verify catalog access and store the development account settings locally. With the isolated SDK environment installed, `.venv-cloudflare/bin/python -m backend.live_cloudflare C01 C02` sends those two synthetic cases to Workers AI and consumes account usage. Specify only the IDs needed. Each case has a 2,048-token completion limit and no automatic retries. The runner stops on quota, rate limit, timeout or provider errors.

Inspect `reports/phase-1/cloudflare-live-*.jsonl`. A match covers schema, kind and item count. Review each answer against the corresponding fixture criteria before acceptance. Keep previous attempts when diagnosing failures.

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
