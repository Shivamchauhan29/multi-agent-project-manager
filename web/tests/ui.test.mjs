import { test } from "node:test"
import assert from "node:assert/strict"
import { setTimeout as pause } from "node:timers/promises"
import { build } from "esbuild"
import { JSDOM } from "jsdom"

const { outputFiles } = await build({
  stdin: {
    contents: `
      import { createRoot } from "react-dom/client"
      import { Workspace } from "./app/workspace"
      import { createDemo } from "./app/demo"
      const source = window.source = createDemo()
      createRoot(document.getElementById("app")).render(<Workspace source={source} />)
    `,
    loader: "tsx", resolveDir: process.cwd(),
  },
  bundle: true, write: false, jsx: "automatic",
})

function mount(t) {
  const { window } = new JSDOM('<div id="app"></div>', { runScripts: "outside-only" })
  t.after(() => window.close())
  window.eval(outputFiles[0].text)
  const doc = window.document
  async function find(selector) {
    for (let attempt = 0; attempt < 100; attempt++) {
      const element = doc.querySelector(selector)
      if (element) return element
      await pause(10)
    }
    assert.fail("Missing " + selector)
  }
  const click = async selector => (await find(selector)).click()
  return { doc, find, click, source: window.source }
}

test("changing accounts clears all PM-only teams", async t => {
  const { doc, find, click } = mount(t)
  await click(".choice")
  assert.equal((await find("ul")).children.length, 4)
  await click("header button")
  await find(".choices")
  assert.equal(doc.querySelector("li"), null)
  await click(".choice:last-child")
  assert.equal((await find("ul")).textContent, "Development")
  assert.equal(doc.body.textContent.includes("pm@example.test"), false)
})

test("refresh drops stale data on an outage and retry recovers", async t => {
  const { doc, find, click, source } = mount(t)
  const profile = source.profile
  await click(".choice")
  await find("ul")
  source.profile = async () => { throw Error("offline") }
  await click(".section-title button")
  await find(".status button")
  assert.equal(doc.querySelector("ul"), null)
  source.profile = profile
  await click(".status button")
  assert.equal((await find("ul")).children.length, 4)
})

test("no membership explains how to get access", async t => {
  const { find, click, source } = mount(t)
  source.profile = async user => ({ id: user.id, projects: [] })
  await click(".choice")
  assert.match((await find(".status p")).textContent, /project manager/)
})

test("a response arriving after logout cannot restore the PM view", async t => {
  const { click, find, doc, source } = mount(t)
  const project = source.project
  let resolve
  source.project = () => new Promise(done => { resolve = done })
  await click(".choice")
  await find("header button")
  await click("header button")
  await find(".choices")
  source.project = project
  await click(".choice:last-child")
  await find("ul")
  resolve(await project({ id: "pm" }))
  await pause(20)
  assert.equal(doc.querySelector("ul").textContent, "Development")
})

test("PM can generate, inspect team proposals and record a selected scope", async t => {
  const { doc, find, click, source } = mount(t)
  const calls = []
  source.reviews = async (user, id, change) => {
    if (!change) return []
    calls.push(change)
    return [{ ...change, document_id: "test", version: calls.length, draft: {
      title: "Referral wallet", summary: "Show rewards", exclusions: [], questions: [],
      requirements: [{ title: "Balance", outcome: "View the balance", acceptance: ["Balance is visible"],
        dependencies: [], proposals: [{ team: "Design", task: "Design the wallet" }] }],
    } }]
  }
  await click(".choice")
  await find(".brief-help button:not(:disabled)")
  await click(".brief-help button")
  await find(".generate:not(:disabled)")
  await click(".generate")
  await find(".document article")
  await click(".agent.lilac")
  assert.match((await find(".task-list")).textContent, /Design the wallet/)
  await click(".review input")
  await click(".review .primary:not(:disabled)")
  await find(".review-note")
  assert.deepEqual([...calls[1].selected], ["Design"])
  assert.equal(calls[1].version, 1)
  await click("header button")
  await find(".choices")
  assert.equal(doc.querySelector(".studio"), null)
})

test("a prompt creates selected tasks directly without a PRD", async t => {
  const { source, find, click, doc } = mount(t)
  const tasks = ["Design", "Development"].map(team => ({
    team, title: team + " reset", description: "Reset flow", acceptance: ["Link works"],
  }))
  source.tasks = {
    list: async () => [],
    plan: async () => ({ request_id: "sample", tasks, questions: [] }),
    create: async (_, id, batch) => {
      assert.equal(batch.tasks.length, 1)
      assert.equal(batch.tasks[0].team, "Development")
      return [{ ...batch.tasks[0], id: "one", created_at: new Date().toISOString() }]
    },
  }
  await click(".choice")
  await click(".brief-help button:not(:disabled)")
  await click(".generate:not(:disabled)")
  await find(".task-edit")
  assert.match((await find(".questions")).textContent, /Testing/)
  const design = [...doc.querySelectorAll(".task-edit")].find(row => row.querySelector("select").value === "Design")
  design.querySelector("input[type=checkbox]").click()
  await click(".generate:not(:disabled)")
  await find(".review-note")
  assert.match(doc.querySelector(".document").textContent, /Development reset/)
  assert.doesNotMatch(doc.querySelector(".document").textContent, /Design reset/)
})

test("member claims, blocks and submits; PM reads the thread and marks done", async t => {
  const { doc, source, click, find } = mount(t)
  let task = {id:"test", team:"Development", title:"Reset link", description:"Reset passwords",
    acceptance:["Link works"], revision:0, status:"todo", assignee_id:null}
  const log = []
  const stages = {claim:"in_progress", block:"blocked", resume:"in_progress", submit:"review", complete:"done"}
  source.tasks = {
    list: async () => [task],
    events: async () => [...log],
    progress: async (user, project, id, change) => {
      assert.equal(task.revision, change.revision)
      task = {...task, status:stages[change.action], assignee_id:"member", assignee_name:"Member",
        revision:task.revision+1, blocker:change.action==="block" ? change.note : null}
      log.unshift({...change, actor_name:user.id, created_at:new Date().toISOString()})
      return [task]
    },
  }
  await click(".choice:last-child")
  await click(".prominent:not(:disabled)")
  await find(".stage.in_progress")
  await click(".work-actions button:nth-child(2)")
  const input = await find(".note-editor textarea")
  assert.equal(doc.querySelector(".note-editor .prominent").disabled, true)
  const win = doc.defaultView
  Object.getOwnPropertyDescriptor(win.HTMLTextAreaElement.prototype, "value").set.call(input, "Need a decision")
  input.dispatchEvent(new win.Event("input", {bubbles:true}))
  await click(".note-editor .prominent:not(:disabled)")
  assert.match((await find(".blocker")).textContent, /Need a decision/)
  await click(".prominent:not(:disabled)")
  await find(".stage.in_progress")
  await click(".prominent:not(:disabled)")
  await find(".stage.review")
  await click("header button")
  await click(".choice")
  await find(".stage.review")
  await click(".history-toggle")
  await find(".event-log p")
  assert.match(doc.querySelector(".event-log").textContent, /Need a decision/)
  await click(".work-actions .prominent:not(:disabled)")
  await find(".stage.done")
  assert.match(doc.querySelector(".hub-card").textContent, /1\/1 done/)
})
