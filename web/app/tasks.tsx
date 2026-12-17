"use client"

import { useEffect, useRef, useState } from "react"
import { Bot, Check, ClipboardList, GitBranch, LoaderCircle, RefreshCw, Sparkles } from "lucide-react"
import { TaskCard, stages, type Stage, type Action, type Activity } from "./progress"
import { agents } from "./studio"
import type { Identity, Role } from "./workspace"

type Task = { team: string, title: string, description: string, acceptance: string[] }
export type Entry = Task & {
  id: string, created_at: string, status: Stage, revision: number,
  assignee_id: string | null, assignee_name: string | null, blocker: string | null
}
type Plan = { request_id: string, tasks: Task[], questions: string[] }
type Batch = { request_id: string, brief: string, tasks: Task[] }
export type TaskSource = {
  progress: (user: Identity, id: string, task: string, change: { action: Action, note: string, revision: number }) => Promise<Entry[]>
  events: (user: Identity, id: string, task: string) => Promise<Activity[]>
  list: (user: Identity, id: string) => Promise<Entry[]>
  plan: (user: Identity, id: string, brief: string) => Promise<Plan>
  create: (user: Identity, id: string, batch: Batch) => Promise<Entry[]>
}
type Props = {
  user: Identity
  project: { id: string, role: Role, teams: { name: string, id: string }[] }
  source: TaskSource
  refresh: () => void
  expire: () => void
}

const sample = "Design should create a password reset screen. Development should implement the reset link and Testing should verify both valid and expired links."

export function TaskBoard({ user, project, source, refresh, expire }: Props) {
  const pm = project.role === "pm"
  const [board, setBoard] = useState<Entry[]>([])
  const [brief, setBrief] = useState("")
  const [plan, setPlan] = useState<Plan>()
  const [skip, setSkip] = useState<number[]>([])
  const [filter, setFilter] = useState("")
  const [busy, setBusy] = useState("loading")
  const [problem, setProblem] = useState("")
  const [notice, setNotice] = useState("")
  const pending = plan?.tasks.filter((_, i) => !skip.includes(i)) ?? []
  const reviewing = !!plan?.tasks.length && !plan.questions.length
  const uncovered = project.teams.filter(({name}) =>
    brief.toLowerCase().includes(name.toLowerCase()) && !pending.some(task => task.team === name))
  const [stage, setStage] = useState("")
  const [syncError, setSyncError] = useState(false)
  const generation = useRef(0)
  const scoped = board.filter(task => !filter || task.team === filter)
  const visible = scoped.filter(task => !stage || task.status === stage)
  const ready = board.every(task => task.revision != null)

  useEffect(() => {
    let active = true
    let loading = false
    async function sync() {
      if (loading || !active) return
      const ticket = generation.current
      loading = true
      try {
        const items = await source.list(user, project.id)
        if (active && ticket === generation.current) {
          setBoard(items)
          setSyncError(false)
        }
      } catch (e) {
        if (!active || ticket !== generation.current) return
        const status = (e as {status?: number}).status
        if (status === 401 || status === 404) {
          setBoard([])
          if (status === 401) expire()
          else refresh()
        } else setSyncError(true)
      } finally {
        loading = false
        if (active) setBusy(value => value === "loading" ? "" : value)
      }
    }
    void sync()
    const timer = window.setInterval(() => { if (!document.hidden) void sync() }, 15000)
    window.addEventListener("focus", sync)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener("focus", sync)
    }
  }, [source, user, project.id])

  async function move(task: Entry, action: Action, note: string) {
    if (busy) return false
    generation.current++
    setBusy("updating")
    setProblem("")
    setNotice("")
    try {
      const items = await source.progress(user, project.id, task.id, {action, note, revision:task.revision})
      generation.current++
      setBoard(items)
      setStage("")
      setSyncError(false)
      return true
    } catch (e) {
      const error = e as Error & {status?: number}
      if (error.status === 401) expire()
      else if (error.status === 404) refresh()
      else {
        setProblem(error.message)
        try { setBoard(await source.list(user, project.id)) }
        catch { setSyncError(true) }
      }
      return false
    } finally {
      setBusy("")
    }
  }

  function revise() {
    setPlan(undefined)
    setSkip([])
    setProblem("")
    setNotice("")
  }

  async function submit() {
    if (busy || !brief.trim()) return
    setProblem("")
    setNotice("")
    setBusy(reviewing ? "saving" : "planning")
    try {
      if (reviewing && plan) {
        const items = await source.create(user, project.id, { brief, request_id: plan.request_id, tasks: pending })
        generation.current++
        setBoard(items)
        setStage("")
        revise()
        setBrief("")
        setFilter("")
        setNotice("Created " + pending.length + (pending.length === 1 ? " task" : " tasks") + " in the team queues.")
      } else {
        const response = await source.plan(user, project.id, brief)
        setPlan(response)
        setSkip([])
        setFilter("")
      }
    } catch (e) {
      const error = e as Error & { status?: number }
      if (error.status === 401) expire()
      else if (error.status === 404) refresh()
      else setProblem(error.message || "Request failed. Please retry.")
    } finally {
      setBusy("")
    }
  }

  function addTask(team: string) {
    if (!plan) return
    setPlan({ ...plan, tasks: [...plan.tasks, { team, title: "", description: "", acceptance: [""] }] })
    setFilter(team)
  }

  function update(index: number, patch: Partial<Task>) {
    if (!plan) return
    setPlan({ ...plan, tasks: plan.tasks.map((task,i) => i === index ? {...task,...patch} : task) })
  }

  const done = board.filter(t => t.status === "done").length
  const blocked = board.filter(t => t.status === "blocked").length
  const invalid = pending.some(task => !task.title.trim() || !task.description.trim() ||
    task.acceptance.some(line => !line.trim()))

  return <section className="studio queue">
    <div className="studio-title"><h1>Team tasks</h1>
      <span className="pill">{pm ? "Project manager" : "Team member"}</span>
      <button className="plain" disabled={!!busy || reviewing} onClick={refresh}><RefreshCw size={15}/>Refresh</button>
    </div>
    {pm && <section className="command" aria-label="Agent hierarchy">
      <div className="map-caption"><GitBranch size={15}/> Agent map</div>
      <div className="hub-card">
        <span className="brain"><Bot size={29}/></span>
        <div><strong>Head Agent</strong><small>GPT-OSS 120B</small></div>
        <span className="signal">{busy === "planning" ? "Planning" : busy ? "Syncing" : reviewing ? "Planning" : blocked ? blocked + " blocked" : board.length ? done + "/" + board.length + " done" : "Ready"}</span>
      </div>
      <div className="branch" style={{ width: 100 - 100 / Math.max(1, project.teams.length) + "%" }}/>
      <div className="squad" style={{gridTemplateColumns: "repeat(" + project.teams.length + ", minmax(0,1fr))"}}>
        {project.teams.map(({name}) => {
          const agent = agents.find(a => a.name === name)
          const Icon = agent?.icon ?? Bot
          const work = board.filter(task => task.team === name)
          const proposed = pending.filter(task => task.team === name)
          const completed = work.filter(t => t.status === "done").length
          const waiting = work.filter(t => t.status === "review").length
          const stuck = work.filter(t => t.status === "blocked").length
          const active = reviewing ? proposed : work.filter(t => t.status !== "done")
          return <button className={"agent " + agent?.color} key={name} aria-pressed={filter === name}
            onClick={() => { setFilter(filter === name ? "" : name); setStage("") }}>
            <span className="agent-line"><span className="agent-icon"><Icon size={18}/></span>{name}</span>
            <span className="task-preview">{active[0]?.title ?? agent?.role}</span>
            <span className="count">{completed}/{work.length} done{reviewing ? " · " + proposed.length + " proposed" :
              stuck ? " · " + stuck + " blocked" : waiting ? " · " + waiting + " in review" : ""}</span>
            <span className="team-meter"><span style={{width: (work.length ? completed/work.length*100 : 0) + "%"}}/></span>
          </button>
        })}
      </div>
    </section>}
    {syncError && <p className="problem">Updates paused. Reconnecting automatically…</p>}
    {!ready && <p className="problem">Apply the task workflow migration in Supabase to enable pickup and review.</p>}
    {problem && <p role="alert" className="problem">{problem}</p>}
    {notice && <p role="status" className="review-note">{notice}</p>}
    <div className={pm ? "desk" : "member-queue"}>
      {pm && <section className="sheet brief">
        <h2><Sparkles size={19}/>Ask the Head Agent</h2>
        <textarea aria-label="Task request" placeholder="What should your teams deliver? Mention teams or let the Head Agent organize the work."
          value={brief} maxLength={12000} disabled={!!busy || reviewing}
          onChange={e => { setBrief(e.target.value); setNotice("") }}/>
        {!!plan?.questions.length && <div className="questions">
          {plan.questions.map(q => <p key={q}>{q}</p>)}Add your answer to the request above.
        </div>}
        <div className="brief-help">
          {!brief && <button disabled={!!busy} onClick={() => setBrief(sample)}>Try an example</button>}
          {reviewing && <button disabled={!!busy} onClick={revise}>Revise request</button>}
          <span>{brief.length.toLocaleString()} / 12,000</span>
        </div>
        <button className="primary generate" disabled={!!busy || !brief.trim() || !project.teams.length ||
          (reviewing && (!pending.length || invalid))} onClick={submit}>
          {busy ? <LoaderCircle className="spin" size={17}/> : reviewing ? <Check size={17}/> : <Sparkles size={17}/>}
          {busy === "saving" ? "Creating…" : busy === "planning" ? "Organizing…" : reviewing ?
            "Create " + pending.length + (pending.length === 1 ? " task" : " tasks") : "Plan team tasks"}
        </button>
        <small>{reviewing ? "Selected tasks go directly to their team queues." : "Review the proposed tasks before creating them."}</small>
      </section>}
      <section className="sheet document">
        <div className="doc-heading"><h2><ClipboardList size={19}/>{reviewing ? "Review tasks" : "Task queue"}</h2>
          {filter && <button className="plain" onClick={() => setFilter("")}>{filter} ×</button>}
          <span>{reviewing ? pending.length + " selected across all teams" : visible.length + " total"}</span>
        </div>
        {!reviewing && ready && <nav className="stage-filters" aria-label="Filter tasks by status">
          <button aria-pressed={!stage} onClick={() => setStage("")}>All {scoped.length}</button>
          {Object.entries(stages).map(([key,title]) => <button key={key} aria-pressed={stage === key}
            onClick={() => setStage(key)}>{title} {scoped.filter(t => t.status === key).length}</button>)}
        </nav>}
        {reviewing && plan ? <fieldset disabled={!!busy}>
          {!!uncovered.length && <div className="questions">
            Mentioned in the request with no selected task: {uncovered.map(team => team.name).join(", ")}.
          </div>}
          <div className="add-tasks">{project.teams.map(team =>
            <button key={team.id} disabled={plan.tasks.length >= 30} onClick={() => addTask(team.name)}>+ {team.name}</button>)}</div>
          {project.teams.filter(team => !filter || filter === team.name).map(({name}) =>
            <div key={name}>{plan.tasks.map((task,i) => task.team !== name ? null :
              <article key={i} className="task-edit">
                <label><input type="checkbox" checked={!skip.includes(i)} onChange={e =>
                  setSkip(e.target.checked ? skip.filter(n => n !== i) : [...skip,i])}/>Include task</label>
                <select aria-label="Assigned team" value={task.team} onChange={e => {
                  update(i,{team:e.target.value}); setFilter("")
                }}>{project.teams.map(t => <option key={t.id}>{t.name}</option>)}</select>
                <label>Task title<input value={task.title} onChange={e => update(i,{title:e.target.value})}/></label>
                <label>Deliverable<textarea value={task.description} onChange={e => update(i,{description:e.target.value})}/></label>
                <label>Done when · one check per line<textarea rows={Math.max(2,task.acceptance.length*2)}
                  value={task.acceptance.join("\n")} onChange={e => update(i,{acceptance:e.target.value.split("\n")})}/></label>
              </article>)}</div>)}
          {filter && !plan.tasks.some(task => task.team === filter) && <p>No proposed tasks for {filter}.</p>}
        </fieldset> : visible.length ? visible.map(task => <TaskCard key={task.id} task={task} pm={pm}
          user={user} project={project.id} source={source} busy={!!busy} move={move}/>) : <div className="await"><ClipboardList size={36}/><strong>{busy === "planning" ? "Organizing your request…" : stage ? "No tasks in this stage" : "No tasks yet"}</strong>
          <p>{stage ? "Select All to see the full queue." : pm ? "Created tasks appear here, grouped by team when you select an agent." : "Your team’s tasks will appear here."}</p></div>}
      </section>
    </div>
  </section>
}
