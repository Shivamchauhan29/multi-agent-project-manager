"use client"

import { useMemo } from "react"
import { createClient } from "@supabase/supabase-js"
import { Workspace, type Source, type Identity } from "./workspace"
import { createDemo } from "./demo"

function realSource(): Source | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
  if (!url || !key) return null
  const { auth } = createClient(url, key)
  const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "")

  async function read(path: string, user: Identity, signal: AbortSignal) {
    const response = await fetch(base + path, {
      headers: { Authorization: "Bearer " + user.token },
      cache: "no-store",
      signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
    })
    if (!response.ok) throw Object.assign(new Error("Request failed"), { status: response.status })
    return response.json()
  }

  async function projectRequest(user: Identity, id: string, path: string, change?: unknown) {
    const response = await fetch(base + "/v1/projects/" + encodeURIComponent(id) + path, {
      method: change ? "POST" : "GET",
      headers: { Authorization: "Bearer " + user.token, "Content-Type": "application/json" },
      body: change ? JSON.stringify(change) : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(65000),
    })
    const data = await response.json()
    if (!response.ok) {
      const message = typeof data.detail === "string" ? data.detail : "Check all required fields."
      throw Object.assign(new Error(message), { status: response.status })
    }
    return data
  }

  return {
    tasks: {
      progress: (user, id, task, change) => projectRequest(user, id, "/tasks/" + task + "/progress", change),
      events: (user, id, task) => projectRequest(user, id, "/tasks/" + task + "/events"),
      list: (user, id) => projectRequest(user, id, "/tasks"),
      plan: (user, id, brief) => projectRequest(user, id, "/tasks/plan", { brief }),
      create: (user, id, batch) => projectRequest(user, id, "/tasks", batch),
    },
    async reviews(user, id, change) {
      const data = await projectRequest(user, id, "/prds", change)
      return change ? [data] : data
    },
    watch(update) {
      const { data } = auth.onAuthStateChange((_event, session) => {
        update(session ? {
          id: session.user.id, email: session.user.email ?? "", token: session.access_token,
        } : null)
      })
      return () => data.subscription.unsubscribe()
    },
    async login(email, password) {
      const { error } = await auth.signInWithPassword({ email, password })
      if (error) throw error
    },
    async logout() {
      const { error } = await auth.signOut({ scope: "local" })
      if (error) throw error
    },
    profile: (user, signal) => read("/v1/me", user, signal),
    project: (user, id, signal) => read("/v1/projects/" + encodeURIComponent(id), user, signal),
  }
}

export default function Home() {
  const source = useMemo(() =>
    process.env.NODE_ENV === "development" && process.env.NEXT_PUBLIC_DEMO === "1"
      ? createDemo() : realSource(), [])
  return <Workspace source={source} />
}
