"use client"

import { useCallback, useEffect, useState, type FormEvent } from "react"
import {
  ArrowRight, Boxes, CheckCheck, ChevronDown, Code2, Eye, EyeOff, Folder,
  Layers, LogOut, Megaphone, PenTool, RefreshCw, UsersRound,
} from "lucide-react"

import { TaskBoard, type TaskSource } from "./tasks"
import { Studio, type Reviews } from "./studio"

export type Role = "pm" | "member"
export type Identity = { id: string, email: string, token: string }
type Project = { id: string, name: string, role: Role }
type Team = { id: string, name: string }
type Context = Project & { teams: Team[] }
export type Source = {
  demo?: boolean
  reviews?: Reviews
  tasks?: TaskSource
  watch: (update: (identity: Identity | null) => void) => () => void
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  profile: (user: Identity, signal: AbortSignal) => Promise<{ id: string, projects: Project[] }>
  project: (user: Identity, id: string, signal: AbortSignal) => Promise<Context>
}

const roles = { pm: "Project manager", member: "Team member" }
const icons = [
  { name: "Development", Icon: Code2, color: "blue" },
  { name: "Design", Icon: PenTool, color: "purple" },
  { name: "Testing", Icon: CheckCheck, color: "teal" },
  { name: "Social Media", Icon: Megaphone, color: "orange" },
]

function Brand() {
  return <div className="brand">
    <svg aria-hidden="true" viewBox="0 0 32 32" width="34" height="34">
      <path fill="#5146dc" d="M2 13.7 29 2l-8 28-6-11 8-11-11 9z" />
      <path fill="#998dff" d="m11 19 3 1.5-3 7z" />
    </svg>Pilot
  </div>
}

function Welcome({ source, error }: { source: Source | null, error: string }) {
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(error)

  async function login(email: string, password: string) {
    if (!source || busy) return
    setBusy(true)
    setMessage("")
    try {
      await source.login(email, password)
    } catch {
      setMessage("Sign-in failed. Check your details and connection, then try again.")
    } finally {
      setBusy(false)
    }
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    void login(String(data.get("email")).trim(), String(data.get("password")))
  }

  return <main className="entry">
    <section className="access">
      <Brand />
      <div className="form-wrap">
        {source?.demo && <div className="tag">Local demo</div>}
        <h1>{source?.demo ? "Choose your view" : "Welcome back"}</h1>
        <p>{source?.demo ? "Explore the same project with two different roles." : "Sign in to see your projects and teams."}</p>
        {source?.demo ? <div className="choices">
          {(["pm","member"] as const).map(role => <button key={role} disabled={busy}
            className="choice" onClick={() => login(role, "")}>
            <span className={role === "pm" ? "glyph purple" : "glyph blue"}>
              {role === "pm" ? <Layers /> : <Code2 />}
            </span>
            <span><strong>{roles[role]}</strong><small>{role === "pm" ? "All four teams" : "Development only"}</small></span>
            <ArrowRight className="arrow" size={20} />
          </button>)}
        </div> : <form onSubmit={submit}>
          <label htmlFor="email">Email address</label>
          <input id="email" type="email" name="email" autoComplete="email" required
            placeholder="you@company.com" disabled={!source || busy} />
          <label htmlFor="password">Password</label>
          <div className="password">
            <input id="password" name="password" type={show ? "text" : "password"}
              autoComplete="current-password" required placeholder="Enter your password" disabled={!source || busy} />
            <button type="button" className="icon" aria-label={show ? "Hide password" : "Show password"}
              onClick={() => setShow(!show)}>{show ? <EyeOff size={19}/> : <Eye size={19}/>}</button>
          </div>
          <button className="primary" disabled={!source || busy}>{busy ? "Signing in…" : "Sign in"} <ArrowRight size={18}/></button>
        </form>}
        {!source && <p className="notice">Sign-in needs a Supabase connection. Add the development settings and restart the web app.</p>}
        {message && <p className="notice" role="alert">{message}</p>}
      </div>
      <small>{source?.demo ? "Sample data only · No account required" : "Need access? Contact your project manager."}</small>
    </section>
    <aside className="art" aria-hidden="true">
      <div className="map">
        <svg viewBox="0 0 400 400">
          {[78, 133, 188].map(r => <circle key={r} cx="200" cy="200" r={r} />)}
          <path d="M53 124C150 93 166 191 200 200S263 113 313 112M96 296C137 301 142 223 200 200S263 292 353 268" />
          <path d="m195 199 14-5-5 14" />
        </svg>
        {icons.map(({Icon, name, color}) => <span key={name} className={"node glyph " + color}><Icon/></span>)}
        <span className="hub"><Layers size={37}/></span>
      </div>
      <h2>One project. Four teams.</h2>
      <p>Development, Design, Testing and Social Media share one workspace.</p>
    </aside>
  </main>
}

type View =
  | { state: "loading" | "empty" | "error" }
  | { state: "ready", projects: Project[], context: Context }

function Dashboard({ source, user, signOut }: {
  source: Source, user: Identity, signOut: (expired?: boolean) => void
}) {
  const [documents, setDocuments] = useState(false)
  const [view, setView] = useState<View>({ state: "loading" })
  const [request, setRequest] = useState({ id: "" })
  function load(id = "") {
    setView({ state: "loading" })
    setRequest({ id })
  }

  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal
    async function read() {
      const profile = await source.profile(user, signal)
      if (profile.id !== user.id) throw Error("Account changed")
      if (!profile.projects.length) return { state: "empty" } as const
      const project = profile.projects.find(p => p.id === request.id) ?? profile.projects[0]
      const context = await source.project(user, project.id, signal)
      if (context.id !== project.id || context.role !== project.role) throw Error("Access changed")
      return { state: "ready", projects: profile.projects, context } as const
    }
    read().then(next => {
      if (!signal.aborted) setView(next)
    }).catch(error => {
      if (signal.aborted) return
      if (error.status === 401) signOut(true)
      else setView({ state: "error" })
    })
    return () => controller.abort()
  }, [source, user, request, signOut])

  return <div className="workspace">
    <header><div className="bar">
      <Brand/>
      {source.demo && <span className="tag">Local demo</span>}
      <span className="email">{user.email}</span>
      <button className="plain" onClick={() => signOut()}><LogOut size={16}/> Sign out</button>
    </div></header>
    <main className="content" aria-live="polite">
      {view.state !== "ready" ? <div className="status">
        <Boxes size={36} />
        {view.state === "loading" && <h2>Loading your projects…</h2>}
        {view.state === "error" && <><h2>Can’t load your workspace</h2><p>Check your connection and try again.</p></>}
        {view.state === "empty" && <><h2>No projects yet</h2><p>Ask your project manager to add you to a project.</p></>}
        {view.state !== "loading" && <button className="plain" onClick={() => load()}><RefreshCw size={16}/>Retry</button>}
      </div> : <>
        <div className="switcher">
          <Folder size={18} />
          <select aria-label="Project" value={view.context.id} onChange={e => load(e.target.value)}>
            {view.projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <ChevronDown size={16}/>
        </div>
        {source.tasks && source.reviews && view.context.role === "pm" &&
          <nav className="work-modes" aria-label="Workspace view">
            <button aria-pressed={!documents} onClick={() => setDocuments(false)}>Team tasks</button>
            <button aria-pressed={documents} onClick={() => setDocuments(true)}>PRD studio</button>
          </nav>}
        {source.tasks && (!documents || view.context.role !== "pm") ? <TaskBoard
          key={view.context.id} project={view.context} user={user} source={source.tasks}
          refresh={() => load(view.context.id)} expire={() => signOut(true)}
        /> : view.context.role === "pm" && source.reviews ? <Studio
          key={view.context.id} project={view.context} user={user} reviews={source.reviews}
          refresh={() => load(view.context.id)} expire={() => signOut(true)}
        /> : <>
        <div className="heading">
          <h1>{view.context.name}</h1>
          <span className="pill"><UsersRound size={15}/>{roles[view.context.role]}</span>
        </div>
        <div className="section-title"><h2>Your teams <span>{view.context.teams.length}</span></h2>
          <button className="plain" onClick={() => load(view.context.id)}><RefreshCw size={15}/>Refresh</button>
        </div>
        {view.context.teams.length === 0 && <p>Ask your project manager to add you to a team.</p>}
        <ul>{view.context.teams.map(team => {
          const { Icon, color } = icons.find(i => i.name === team.name) ?? { Icon: Boxes, color: "blue" }
          return <li key={team.id}><span className={"glyph " + color}><Icon/></span>
            <strong>{team.name}</strong>
          </li>
        })}</ul></>}
      </>}
    </main>
  </div>
}

export function Workspace({ source }: { source: Source | null }) {
  const [user, setUser] = useState<Identity | null | undefined>(undefined)
  const [message, setMessage] = useState("")
  const [leaving, setLeaving] = useState(false)

  useEffect(() => source?.watch(setUser), [source])
  const signOut = useCallback((expired = false) => {
    if (!source) return
    setLeaving(true)
    setUser(null)
    setMessage(expired ? "Your session expired. Please sign in again." : "")
    source.logout().catch(() => {
      setMessage("Couldn’t finish signing out. Check your connection and retry.")
    }).finally(() => {
      setUser(null)
      setLeaving(false)
    })
  }, [source])

  if ((source && user === undefined) || leaving) return <main className="status" role="status">{leaving ? "Signing out…" : "Opening Pilot…"}</main>
  if (!user || !source) return <Welcome source={source} error={message}/>
  return <Dashboard key={user.id} source={source} user={user} signOut={signOut}/>
}
