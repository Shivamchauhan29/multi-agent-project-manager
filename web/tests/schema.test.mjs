import { execFileSync } from "node:child_process"
import { fileURLToPath } from "node:url"
import { readFile } from "node:fs/promises"
import assert from "node:assert/strict"
import { test, before, after } from "node:test"
import { PGlite } from "@electric-sql/pglite"
import { vector } from "@electric-sql/pglite/vector"

const db = new PGlite({ extensions: { vector } })
const sql = name => readFile(new URL("../../supabase/" + name, import.meta.url), "utf8")
const pm = "40000000-0000-4000-8000-000000000001"
const member = "40000000-0000-4000-8000-000000000002"

async function createAuth(db) {
  // Reproduce the Auth interface needed by the migration, not Supabase Auth itself.
  await db.exec(`
    create role anon nologin;
    create role authenticated nologin;
    create schema auth;
    create table auth.users(id uuid primary key, email text unique);
    create function auth.uid() returns uuid language sql stable as
      $$ select current_setting('request.jwt.claim.sub', true)::uuid $$;
    grant usage on schema auth to authenticated;
    insert into auth.users values ('${pm}', 'pm@example.test'), ('${member}', 'member@example.test');
  `)
}

before(async () => {
  await createAuth(db)
  await db.exec(await sql("migrations/202612170001_project_context.sql"))
  const seed = await sql("seed.sql")
  await db.exec(seed)
  await db.exec(seed)
})
after(() => db.close())

async function readAs(id) {
  return db.transaction(async tx => {
    await tx.query("select set_config('request.jwt.claim.sub', $1, true)", [id])
    await tx.exec("set local role authenticated")
    async function column(query, key = "name") {
      return (await tx.query(query)).rows.map(row => row[key])
    }
    return {
      orgs: await column("select name from organisations"),
      projects: await column("select name from projects"),
      teams: await column("select name from teams order by name"),
      roles: await column("select role from project_memberships", "role"),
      members: await column("select user_id from team_memberships", "user_id"),
    }
  })
}

test("clean migration, pgvector and two seed runs", async () => {
  const counts = []
  for (const table of ["organisations", "projects", "teams", "project_memberships", "team_memberships"]) {
    counts.push((await db.query("select count(*)::int as n from " + table)).rows[0].n)
  }
  assert.deepEqual(counts, [1, 2, 4, 2, 1])
  const query = "select extensions.vector_dims(array_fill(1.0::real, array[1024])::extensions.vector(1024)) as dims"
  assert.equal((await db.query(query)).rows[0].dims, 1024)
})

test("PM sees A and four teams, member sees A and Development", async () => {
  const common = { orgs: ["Pilot Lab"], projects: ["Project A"] }
  assert.deepEqual(await readAs(pm), { ...common, teams: ["Design", "Development", "Social Media", "Testing"], roles: ["pm"], members: [] })
  assert.deepEqual(await readAs(member), { ...common, teams: ["Development"], roles: ["member"], members: [member] })
})

test("team assignments require a matching project", async () => {
  await assert.rejects(db.exec(`
    insert into team_memberships(project_id,team_id,user_id)
    select p.id, t.id, '${member}' from teams t cross join projects p
    where t.name = 'Development' and p.name = 'Project B'
  `), { code: "23503" })
})

test("anonymous users cannot read projects, signed-in users cannot grant access", async () => {
  for (const [role, query] of [
    ["anon", "select * from projects"],
    ["authenticated", "update project_memberships set role = 'pm'"],
  ]) {
    await assert.rejects(db.transaction(tx => tx.exec("set local role " + role + "; " + query)), { code: "42501" })
  }
})

test("hosted check SQL revokes only the sample member and restores access", async () => {
  const before = await readAs(member)
  const manager = await readAs(pm)
  try {
    await db.exec(await sql("revoke_member.sql"))
    assert.deepEqual(await readAs(member), { orgs: [], projects: [], teams: [], roles: [], members: [] })
    assert.deepEqual(await readAs(pm), manager)
  } finally {
    await db.exec(await sql("restore_member.sql"))
  }
  assert.deepEqual(await readAs(member), before)
})

test("revocation hides project and teams on the next read, then seed restores access", async () => {
  for (const id of [pm, member]) {
    const before = await readAs(id)
    await db.query("delete from project_memberships where user_id = $1", [id])
    try {
      assert.deepEqual(await readAs(id), { orgs: [], projects: [], teams: [], roles: [], members: [] })
    } finally {
      await db.exec(await sql("seed.sql"))
    }
    assert.deepEqual(await readAs(id), before)
  }
})

test("SQL editor setup initializes once, preserves revoked access and rejects partial schemas", async t => {
  const fresh = new PGlite({ extensions: { vector } })
  t.after(() => fresh.close())
  const script = fileURLToPath(new URL("../../supabase/setup.py", import.meta.url))
  const setup = execFileSync("python3", [script], { encoding: "utf8" })
  await createAuth(fresh)
  await fresh.exec("create table public.projects (id uuid)")
  await assert.rejects(fresh.exec(setup), /Partial Pilot schema/)
  await fresh.exec("rollback")
  await fresh.exec("drop table public.projects")
  await fresh.exec("delete from auth.users where email = 'member@example.test'")
  await assert.rejects(fresh.exec(setup), /Create both Auth users/)
  await fresh.exec("rollback")
  await fresh.exec(`insert into auth.users values ('${member}', 'member@example.test')`)
  const summary = async () => (await fresh.exec(setup)).at(-1).rows
  const initial = await summary()
  assert.deepEqual(initial.map(r => [r.project_role, r.assigned_team_count]), [["pm", 4], ["member", 1]])
  assert.equal(initial[1].assigned_teams, "Development")
  assert.deepEqual(await summary(), initial)
  await fresh.query("delete from project_memberships where user_id = $1", [member])
  assert.deepEqual(await summary(), [initial[0]])
})

test("offline fixture ranks simulated vectors and drops its temporary table", async () => {
  const root = fileURLToPath(new URL("../../", import.meta.url))
  const script = `
from backend.check_embeddings import fixture_sql
a = [1, 0] + [0] * 1022
b = [0, 1] + [0] * 1022
print(fixture_sql([a, b, a]))
`
  const fixture = execFileSync("python3", ["-B", "-c", script], { cwd: root, encoding: "utf8" })
  const results = await db.exec(fixture)
  const row = results.find(result => result.rows.length).rows[0]
  assert.deepEqual(row.ranked_ids, ["A", "B"])
  assert.equal(row.passed, true)
  const cleanup = await db.query("select to_regclass('pg_temp.pilot_retrieval') as fixture")
  assert.equal(cleanup.rows[0].fixture, null)
})

test("task batches are atomic, retry-safe and restricted by live team membership", async () => {
  const migration = await sql("migrations/202612170002_team_tasks.sql")
  await db.exec(migration)
  const project = "20000000-0000-4000-8000-000000000001"
  const key = "50000000-0000-4000-8000-000000000001"
  const items = [1, 2].map(n => ({
    team_id: "30000000-0000-4000-8000-00000000000" + n,
    title: "Task " + n, description: "Deliver", acceptance: ["Can verify"],
  }))
  const asUser = (id, query, args = []) => db.transaction(async tx => {
    await tx.query("select set_config('request.jwt.claim.sub', $1, true)", [id])
    await tx.exec("set local role authenticated")
    return (await tx.query(query, args)).rows
  })
  const publish = (id, tasks, request = key) => asUser(id,
    "select public.publish_task_batch($1,$2,$3,$4) as batch",
    [project, request, "Private brief", JSON.stringify(tasks)])
  await assert.rejects(publish(member, items), /PM membership/)
  await assert.rejects(publish(pm, [items[0], {...items[1], team_id: key}]), /foreign key/)
  assert.deepEqual(await asUser(pm, "select id from task_batches"), [])
  const first = await publish(pm, items)
  await db.exec(migration)
  assert.deepEqual(await publish(pm, items), first)
  await assert.rejects(publish(pm, items.slice(1)), /different content/)
  assert.equal((await asUser(pm, "select id from team_tasks")).length, 2)
  assert.deepEqual(await asUser(member, "select title from team_tasks"), [{title: "Task 1"}])
  assert.deepEqual(await asUser(member, "select brief from task_batches"), [])
  await assert.rejects(asUser(pm, "delete from team_tasks"), /permission denied/)
  await assert.rejects(asUser(member, "insert into team_tasks default values"), /permission denied/)
  try {
    await db.exec(await sql("revoke_member.sql"))
    assert.deepEqual(await asUser(member, "select title from team_tasks"), [])
  } finally {
    await db.exec(await sql("restore_member.sql"))
  }
})

test("task lifecycle checks ownership, PM review, history, retries and revocation", async () => {
  await db.exec(await sql("migrations/202612170002_team_tasks.sql"))
  const migration = await sql("migrations/20261217102302_task_workflow.sql")
  await db.exec(migration)
  const project = "20000000-0000-4000-8000-000000000001"
  const asUser = (id, query, args = []) => db.transaction(async tx => {
    await tx.query("select set_config('request.jwt.claim.sub', $1, true)", [id])
    await tx.exec("set local role authenticated")
    return (await tx.query(query, args)).rows
  })
  const items = [1, 2].map(n => ({
    team_id: "30000000-0000-4000-8000-00000000000" + n,
    title: "Flow " + n, description: "Test flow", acceptance: ["Ready"],
  }))
  const [{batch}] = await asUser(pm,
    "select publish_task_batch($1,gen_random_uuid(),'Flow',$2) as batch", [project, JSON.stringify(items)])
  const [dev, design] = await asUser(pm, "select id from team_tasks where batch_id=$1 order by position", [batch])
  const move = (user, rev, action, note = "", task = dev) =>
    asUser(user, "select advance_team_task($1,$2,$3,$4,$5)", [project, task.id, rev, action, note])
  await assert.rejects(move(member, 0, "claim", "", design), /Access denied/)
  await assert.rejects(move(pm, 0, "claim"), /unavailable/)
  await move(member, 0, "claim")
  await assert.rejects(move(member, 0, "claim"), /Task changed/)
  await assert.rejects(move(member, 1, "block"), /reason/)
  await move(member, 1, "block", "Need a decision")
  await move(pm, 2, "comment", "Proceed")
  await move(member, 3, "resume")
  await move(member, 4, "submit")
  await assert.rejects(move(member, 5, "complete"), /unavailable/)
  await move(pm, 5, "changes", "Fix layout")
  await move(member, 6, "submit")
  await move(pm, 7, "complete")
  await assert.rejects(move(pm, 8, "reopen"), /reason/)
  await move(pm, 8, "reopen", "Regression")
  await move(pm, 9, "release")
  await db.exec(migration)
  const history = () => asUser(member, "select * from task_events where task_id=$1 order by revision", [dev.id])
  const events = await history()
  assert.equal(events.length, 11)
  assert.equal(events[3].note, "Proceed")
  assert.equal(events[8].status, "done")
  assert.equal(events[10].status, "todo")
  await assert.rejects(asUser(member, "update team_tasks set status='done'"), /permission denied/)
  await db.exec(await sql("revoke_member.sql"))
  try {
    assert.deepEqual(await history(), [])
    await assert.rejects(move(member, 10, "claim"), /Access denied/)
  } finally {
    await db.exec(await sql("restore_member.sql"))
  }
})
