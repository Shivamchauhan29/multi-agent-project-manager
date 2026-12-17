"use client"

import { useEffect, useState } from "react"
import { Check, ChevronDown, Clock3, MessageSquare, UserRound } from "lucide-react"
import type { Identity } from "./workspace"
import type { Entry, TaskSource } from "./tasks"

export const stages = {
  todo: "To do", in_progress: "In progress", blocked: "Blocked", review: "In review", done: "Done",
}
export type Stage = keyof typeof stages
const labels = {
  claim: "Pick up task", block: "Mark blocked", resume: "Resume work", submit: "Submit for review",
  changes: "Request changes", complete: "Mark done", reopen: "Reopen", release: "Return to queue",
  comment: "Send message",
}
export type Action = keyof typeof labels
const past = {
  created: "created the task", claim: "picked up the task", block: "reported a blocker",
  resume: "resumed work", submit: "submitted for review", changes: "requested changes",
  complete: "marked done", reopen: "reopened the task", release: "returned it to the queue",
  comment: "commented",
}
export type Activity = {
  revision: number, action: keyof typeof past, actor_name: string, created_at: string, note: string
}

function choices(status: Stage, pm: boolean, mine: boolean): Action[] {
  if (pm) {
    if (status === "review") return ["complete", "changes", "release"]
    if (status === "done") return ["reopen"]
    if (status === "blocked") return ["resume", "release"]
    if (status === "in_progress") return ["release"]
  } else {
    if (status === "todo") return ["claim"]
    if (mine && status === "in_progress") return ["submit", "block", "release"]
    if (mine && status === "blocked") return ["resume", "release"]
  }
  return []
}

type Props = {
  task: Entry, pm: boolean, user: Identity, project: string, source: TaskSource,
  busy: boolean, move: (task: Entry, action: Action, note: string) => Promise<boolean>
}

export function TaskCard({ task, pm, user, project, source, busy, move }: Props) {
  const [expanded, setExpanded] = useState(false)
  const [events, setEvents] = useState<Activity[]>([])
  const [error, setError] = useState(false)
  const [note, setNote] = useState("")
  const [action, setAction] = useState<Action>()
  const mine = task.assignee_id === user.id
  const status = task.status ?? "todo"
  const available = choices(status, pm, mine)
  const ready = task.revision != null
  useEffect(() => {
    if (!expanded || !ready) return
    let active = true
    setError(false)
    source.events(user, project, task.id).then(rows => {
      if (active) setEvents(rows)
    }).catch(() => { if (active) setError(true) })
    return () => { active = false }
  }, [source, user, project, task.id, task.revision, expanded, ready])

  async function send(next: Action, message = "") {
    if (await move(task, next, message)) {
      setNote("")
      setAction(undefined)
      if (message) setExpanded(true)
    }
  }

  function choose(next: Action) {
    if (["reopen","block","changes","comment","release"].includes(next)) {
      setAction(next)
    } else {
      void send(next)
    }
  }

  return <article className="work-card">
    <div className="work-byline">
      <span className={"stage " + status}>{stages[status]}</span>
      <b>{task.team}</b>
      <span><UserRound size={13}/>{mine ? "You" : task.assignee_name || "Unassigned"}</span>
    </div>
    <h4>{task.title}</h4>
    <p>{task.description}</p>
    {task.blocker && <div className="blocker"><b>Blocked</b> · {task.blocker}</div>}
    <b>Done when</b>
    {task.acceptance.map((line,i) => <div className="criterion" key={i}><Check size={15}/>{line}</div>)}
    {ready && <>
      <div className="work-actions">
        {available.map(next => <button key={next} disabled={busy || !!action}
          className={["complete","claim","submit","resume"].includes(next) ? "prominent" : ""}
          onClick={() => choose(next)}>{labels[next]}</button>)}
        <button disabled={busy || !!action} onClick={() => choose("comment")}><MessageSquare size={14}/>{pm ? "Reply" : "Ask PM"}</button>
      </div>
      {action && <div className="note-editor">
        <label>{action === "comment" ? "Message on this task" : labels[action] + " · reason"}
          <textarea autoFocus maxLength={2000} rows={2} value={note} disabled={busy} onChange={e => setNote(e.target.value)}/>
        </label>
        <div className="work-actions">
          <button disabled={busy} onClick={() => { setNote(""); setAction(undefined) }}>Cancel</button>
          <button className="prominent" disabled={busy || !note.trim()} onClick={() => send(action,note.trim())}>{labels[action]}</button>
        </div>
      </div>}
      <button className="history-toggle" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
        <Clock3 size={14}/> Activity · {task.revision+1}<ChevronDown size={14}/>
      </button>
      {expanded && <div className="event-log">
        {error ? <p role="alert">Couldn’t load activity. Close and reopen to retry.</p> :
          events.map(event => <div key={event.revision}>
            <strong>{event.actor_name}</strong> {past[event.action]}
            <time>{new Date(event.created_at).toLocaleString()}</time>
            {event.note && <p>{event.note}</p>}
          </div>)}
      </div>}
    </>}
  </article>
}
