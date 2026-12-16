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
