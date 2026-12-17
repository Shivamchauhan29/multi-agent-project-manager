"use client"

import { useEffect, useState } from "react"
import { ArrowUpRight, Bot, Check, ChevronDown, Code2, FileText, GitBranch, History, LoaderCircle, Megaphone, PenTool, Plus, RefreshCw, ShieldCheck, Sparkles, X } from "lucide-react"
import type { Identity } from "./workspace"

type Requirement = {
  title: string
  outcome: string
  acceptance: string[]
  dependencies: string[]
  proposals: { team: string, task: string }[]
}
type Draft = {
  title: string
  summary: string
  requirements: Requirement[]
  exclusions: string[]
  questions: string[]
}
type Change = {
  action: "generate" | "edit" | "approve" | "reject"
  brief: string
  document_id?: string
  version: number
  draft?: Draft
  selected: string[]
}
type Revision = Change & { document_id: string, draft: Draft, saved_at: string }
export type Reviews = (user: Identity, id: string, change?: Change) => Promise<Revision[]>
type Props = {
  project: { id: string, teams: { name: string, id: string }[] }
  user: Identity
  reviews: Reviews
  refresh: () => void
  expire: () => void
}

export const agents = [
  { name: "Design", icon: PenTool, color: "lilac", role: "Flows & interface" },
  { name: "Development", icon: Code2, color: "sky", role: "Features & integration" },
  { name: "Testing", icon: ShieldCheck, color: "mint", role: "Quality & coverage" },
  { name: "Social Media", icon: Megaphone, color: "peach", role: "Launch & outreach" },
]
const example = "Let signed-in customers invite a friend with a referral link. Credit a reward after the friend’s first paid order. Show pending and credited rewards in the wallet. Test repeat orders and create a launch post. Exclude paid ads."
const label = { generate: "Draft", edit: "Edited", approve: "Reviewed", reject: "Rejected" }

export function Studio({ project, user, reviews, refresh, expire }: Props) {
  const [versions, setVersions] = useState<Revision[]>([])
  const [current, setCurrent] = useState<Revision>()
  const [brief, setBrief] = useState("")
  const [draft, setDraft] = useState<Draft>()
  const [selected, setSelected] = useState<string[]>([])
  const [busy, setBusy] = useState("loading")
  const [error, setError] = useState("")
  const [focus, setFocus] = useState("")
  const [editing, setEditing] = useState(false)
  const [compare, setCompare] = useState(false)
  const teams = project.teams.map(t => t.name)
  const group = versions.filter(v => v.document_id === current?.document_id)
  const older = group.find(v => v.version < (current?.version ?? 0))
  const past = !!current && current !== group[0]
  const decided = current?.action === "approve" || current?.action === "reject"
  const revised = !!current && brief !== current.brief
  const tasks = draft?.requirements.flatMap((r, index) =>
    r.proposals.map(p => ({ ...p, requirement: index + 1 }))) ?? []
  const proposed = [...new Set(tasks.map(p => p.team))]
  const generating = busy === "generate"

  function open(version?: Revision) {
    setCurrent(version)
    setBrief(version?.brief ?? "")
    setDraft(version?.draft)
    setSelected(version?.selected ?? [])
    setEditing(false)
    setFocus("")
    setError("")
    setCompare(false)
  }

  useEffect(() => {
    let active = true
    reviews(user, project.id).then(rows => {
      if (active) {
        setVersions(rows)
        open(rows[0])
      }
    }).catch(() => {
      if (active) setError("Couldn’t load version history. Refresh to reconnect.")
    }).finally(() => { if (active) setBusy("") })
    return () => { active = false }
  }, [project.id, reviews, user])

  async function save(action: Change["action"]) {
    if (busy || past) return
    setBusy(action)
    setError("")
    try {
      const [next] = await reviews(user, project.id, {
        action, brief: brief.trim(), document_id: current?.document_id,
        version: current?.version ?? 0, selected,
        draft: action === "generate" ? undefined : draft,
      })
      setVersions(rows => [next, ...rows])
      open(next)
    } catch (e) {
      const problem = e as Error & { status?: number }
      if (problem.status === 401) expire()
      else if (problem.status === 404) refresh()
      else setError(problem.message || "Couldn’t save this version. Try again.")
    } finally {
      setBusy("")
    }
  }

  function field(value: string, change: (s: string) => void, name: string) {
    return editing ? <textarea aria-label={name} rows={Math.min(6, 1 + Math.floor(value.length / 65))}
      value={value} onChange={e => change(e.target.value)} /> : value
  }

  function update(index: number, patch: Partial<Requirement>) {
    if (!draft) return
    setDraft({ ...draft, requirements: draft.requirements.map((r, i) => i === index ? { ...r, ...patch } : r) })
  }

  return <section className="studio">
    <div className="studio-tools">
      <label><History size={16}/><select aria-label="PRD history" disabled={!!busy || editing}
        value={current ? versions.indexOf(current) : -1}
        onChange={e => open(versions[Number(e.target.value)])}>
        <option value={-1}>New request</option>
        {versions.map((v, i) => <option key={i} value={i}>{v.draft.title} · v{v.version} · {label[v.action]}</option>)}
      </select><ChevronDown size={14}/></label>
      <button aria-label="Refresh project" disabled={!!busy || editing} onClick={refresh}><RefreshCw size={16}/></button>
      <button disabled={!!busy || editing} onClick={() => open()}><Plus size={16}/>New PRD</button>
    </div>
    <div className="studio-title"><h1>Agent workspace</h1><span className="pill">Project manager</span></div>
    <section className="command" aria-label="Agent hierarchy">
      <div className="map-caption"><GitBranch size={15}/> Agent map</div>
      <div className="hub-card">
        <span className="brain"><Bot size={29}/></span>
        <div><strong>Head Agent</strong><small>GPT-OSS 120B</small></div>
        <span className="signal">{generating ? "Drafting" : busy ? "Syncing" : draft ? label[current!.action] : "Ready"}</span>
      </div>
      <div className="branch" style={{width: (100 - 100 / Math.max(1, teams.length)) + "%"}}/>
      <div className="squad" style={{ gridTemplateColumns: "repeat(" + teams.length + ", minmax(0, 1fr))" }}>
        {teams.map(name => {
          const agent = agents.find(a => a.name === name)
          const Icon = agent?.icon ?? Bot
          const work = tasks.filter(p => p.team === name)
          const approved = current?.selected.includes(name) && !editing
          return <button key={name} className={"agent " + agent?.color} aria-pressed={focus === name}
            onClick={() => setFocus(focus === name ? "" : name)}>
            <span className="agent-line"><span className="agent-icon"><Icon size={18}/></span>{name}<ArrowUpRight size={15}/></span>
            <span className="task-preview">{work[0]?.task ?? agent?.role ?? "Team agent"}</span>
            <span className="count">{work.length} {work.length === 1 ? "task" : "tasks"} · {approved ? "Approved scope" : current?.action === "reject" ? "Rejected" : work.length ? "Proposed" : "Standby"}</span>
          </button>
        })}
      </div>
      {focus && <div className="task-list">
        <button aria-label="Close tasks" onClick={() => setFocus("")}><X size={17}/></button>
        <strong>{focus} · {current?.selected.includes(focus) && !editing ? "Approved scope" : "Task proposals"}</strong>
        {tasks.filter(t => t.team === focus).map((t, i) => <p key={i}>R{t.requirement} · {t.task}</p>)}
        {!tasks.some(t => t.team === focus) && <p>No tasks proposed for this team.</p>}
      </div>}
    </section>
    {error && <p className="problem" role="alert">{error}</p>}
    <div className="desk">
      <section className="sheet brief">
        <h2><Sparkles size={19}/>Project brief</h2>
        <textarea aria-label="Project brief" value={brief} disabled={!!busy || past || editing} maxLength={12000}
          placeholder="Describe the feature, paste meeting notes or share a customer request…"
          onChange={e => setBrief(e.target.value)}/>
        <div className="brief-help">{!brief && <button onClick={() => setBrief(example)} disabled={!!busy}>Use sample brief</button>}<span>{brief.length.toLocaleString()} / 12,000</span></div>
        <button className="primary generate" disabled={!brief.trim() || !!busy || past || editing || !teams.length} onClick={() => save("generate")}>
          {generating ? <LoaderCircle className="spin" size={18}/> : <Sparkles size={18}/>}
          {generating ? "Drafting PRD…" : draft ? "Generate revision" : "Generate PRD"}</button>
        <small>Uses Cloudflare Workers AI · GPT-OSS 120B</small>
        {revised && <p>Showing the saved draft until you generate a revision.</p>}
        {current && <details><summary>Source · v{current.version}</summary><small>{new Date(current.saved_at).toLocaleString()}</small><p>{current.brief}</p></details>}
        {older && <button className="plain" onClick={() => setCompare(!compare)}>{compare ? "Hide previous version" : "Compare with v" + older.version}</button>}
        {compare && older && <div className="previous"><strong>{older.draft.title}</strong><p>{older.draft.summary}</p>
          {older.draft.requirements.map((r,i) => <div key={i}><b>R{i+1} · {r.title}</b><p>{r.outcome}</p>
            {[...r.acceptance,...r.dependencies,...r.proposals.map(p => p.team + " · " + p.task)].map((a,j) => <p key={j}>{a}</p>)}</div>)}
          <p>{[...older.draft.questions,...older.draft.exclusions].join(" · ")}</p></div>}
      </section>
      <section className="sheet document">
        <div className="doc-heading"><h2><FileText size={19}/>Requirements</h2>
          {current && <span>v{current.version} · {past ? "History" : label[current.action]}</span>}
          {current && !past && !editing && <button className="plain" disabled={!!busy || revised} onClick={() => setEditing(true)}>Edit</button>}
        </div>
        {!draft ? <div className="await"><FileText size={38}/><strong>{generating ? "Head Agent is drafting…" : "Your PRD will appear here"}</strong>
          <p>{generating ? "Checking requirements and team scopes." : "Generate a draft to review requirements and proposed team tasks."}</p></div> : <>
          <h3>{field(draft.title, title => setDraft({...draft,title}), "PRD title")}</h3>
          <p>{field(draft.summary, summary => setDraft({...draft,summary}), "Summary")}</p>
          {draft.requirements.map((r,i) => <article key={i}>
            <h4>R{i+1} · {field(r.title, title => update(i,{title}), "Requirement title")}</h4>
            <p>{field(r.outcome, outcome => update(i,{outcome}), "User outcome")}</p>
            <b>Acceptance criteria</b>
            {r.acceptance.map((a,j) => <div key={j} className="criterion"><Check size={16}/>{field(a, text =>
              update(i,{acceptance:r.acceptance.map((v,k) => k === j ? text : v)}), "Acceptance criterion")}</div>)}
            {editing ? <label>Dependencies · one per line<textarea value={r.dependencies.join("\n")}
              onChange={e => update(i, { dependencies: e.target.value ? e.target.value.split("\n") : [] })}/></label>
              : !!r.dependencies.length && <p>Depends on {r.dependencies.join(", ")}</p>}
            {r.proposals.map((p,j) => <div key={j} className="proposal"><b>{p.team}</b>
              {field(p.task, task => update(i,{proposals:r.proposals.map((v,k) => j === k ? {...v,task} : v)}), "Proposed task")}</div>)}
          </article>)}
          {editing ? <label>Out of scope · one per line<textarea value={draft.exclusions.join("\n")}
            onChange={e => setDraft({...draft, exclusions:e.target.value ? e.target.value.split("\n") : []})}/></label>
            : !!draft.exclusions.length && <p><b>Out of scope</b> · {draft.exclusions.join(" · ")}</p>}
          {!!draft.questions.length && <div className="questions"><b>Open questions</b>
            {draft.questions.map((q,i) => <p key={i}>{q}</p>)}Add answers to your brief and generate a revision.</div>}
          {editing ? <div className="actions">
            <button className="plain" disabled={!!busy} onClick={() => open(current)}>Cancel</button>
            <button className="primary" disabled={!!busy} onClick={() => save("edit")}>Save new version</button>
          </div> : decided ? <p className="review-note">{current?.action === "reject" ? "Draft rejected" : "Scope approved for " + current?.selected.join(", ")} · No tasks dispatched</p>
          : !past && <div className="review">
            <b>Review team scopes</b><p>Check the brief for assumptions. Approval records your decision without dispatching tasks.</p>
            {proposed.map(name => <label key={name}><input type="checkbox" disabled={!!busy || revised}
              checked={selected.includes(name)} onChange={e => setSelected(e.target.checked ? [...selected,name] : selected.filter(n => n !== name))}/>{name}</label>)}
            <div className="actions"><button className="plain" disabled={!!busy || revised} onClick={() => save("reject")}>Reject</button>
              <button className="primary" disabled={!!busy || revised || !selected.length || !!draft.questions.length} onClick={() => save("approve")}>Approve selected</button></div>
          </div>}
        </>}
      </section>
    </div>
  </section>
}
