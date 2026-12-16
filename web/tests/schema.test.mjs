import { readFile } from "node:fs/promises"
import assert from "node:assert/strict"
import { test, before, after } from "node:test"
import { PGlite } from "@electric-sql/pglite"
import { vector } from "@electric-sql/pglite/vector"

const db = new PGlite({ extensions: { vector } })
const sql = name => readFile(new URL("../../supabase/" + name, import.meta.url), "utf8")
const pm = "40000000-0000-4000-8000-000000000001"
const member = "40000000-0000-4000-8000-000000000002"

before(async () => {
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
