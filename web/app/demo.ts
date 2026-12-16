import type { Identity, Role, Source } from "./workspace"

// No tokens or real project data. This adapter is used by the local preview only.
export function createDemo(): Source {
  let update: (user: Identity | null) => void = () => {}
  const project = (role: Role) => ({ id: "a", name: "Project A", role })
  const roleOf = (user: Identity) => user.id === "pm" ? "pm" : "member"
  return {
    demo: true,
    watch(callback) {
      update = callback
      update(null)
      return () => { update = () => {} }
    },
    async login(role) {
      update({ id: role, email: role + "@example.test", token: "" })
    },
    async logout() { update(null) },
    async profile(user) { return { id: user.id, projects: [project(roleOf(user))] } },
    async project(user) {
      const names = ["Development", "Design", "Testing", "Social Media"]
      return {
        ...project(roleOf(user)),
        teams: names.slice(0, user.id === "pm" ? 4 : 1).map(name => ({ id: name, name })),
      }
    },
  }
}
