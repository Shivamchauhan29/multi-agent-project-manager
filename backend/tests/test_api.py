import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from backend.app import drafts
from uuid import UUID

import httpx
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.settings import Settings, checklist


def uid(n):
    return str(UUID(int=n))


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.active = True
        self.calls = []
        self.settings = Settings("https://example.invalid", "test-key")
        self.api = create_app(self.settings, transport=httpx.MockTransport(self.supabase))
        self.client = self.enterContext(TestClient(self.api))

    def supabase(self, request):
        self.calls.append(request.url.path)
        if request.url.path == "/rest/v1/rpc/publish_task_batch":
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.headers["authorization"], "Bearer pm")
            payload = json.loads(request.content)
            self.assertEqual(payload["p_project_id"], uid(3))
            self.assertEqual([t["team_id"] for t in payload["p_items"]], [uid(5), uid(6)][:len(payload["p_items"])])
            if self.batch and self.batch != payload:
                return httpx.Response(409)
            self.batch = payload
            return httpx.Response(200, json=uid(9))
        if request.url.path == "/rest/v1/team_tasks":
            self.assertEqual(request.url.params["project_id"], "eq." + uid(3))
            rows = self.batch["p_items"] if self.batch else []
            return httpx.Response(200, json=rows)
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.headers["apikey"], self.settings.key)
        token = request.headers["authorization"].split(" ")[1]
        if token == "timeout":
            raise httpx.ReadTimeout("simulation")
        if token == "invalid":
            return httpx.Response(403)
        who = uid(1 if token == "pm" else 2)
        if request.url.path == "/auth/v1/user":
            return httpx.Response(200, json={"id": who})
        self.assertEqual(request.url.path, "/rest/v1/project_memberships")
        params = request.url.params
        self.assertEqual(params["user_id"], "eq." + who)
        if token == "down":
            return httpx.Response(500, text="private debug data")
        if not self.active or params.get("project_id", "eq." + uid(3)) != "eq." + uid(3):
            return httpx.Response(200, json=[])
        project = {"id": uid(3), "name": "Project A"}
        if "project_id" in params:
            self.assertEqual(params["select"], "role,projects!inner(id,name,teams(id,name))")
            names = ["Development", "Testing", "Design", "Social Media"]
            project["teams"] = [{"id": uid(5 + i), "name": name}
                                for i, name in enumerate(names if token == "pm" else names[:1])]
        else:
            self.assertEqual(params["select"], "role,projects!inner(id,name)")
        return httpx.Response(200, json=[{"role": token, "projects": project}])

    def get(self, path, token):
        return self.client.get(path, headers={"Authorization": "Bearer " + token})

    def test_health_with_no_settings_or_providers(self):
        def forbidden(request):
            self.fail("Health must not use external services")

        app = create_app(Settings("", ""), transport=httpx.MockTransport(forbidden))
        with TestClient(app) as client:
            response = client.get("/health")
            self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))
            self.assertEqual(client.get("/v1/me").status_code, 401)
            self.assertEqual(client.get("/v1/me", headers={"Authorization": "Bearer x"}).status_code, 503)

    def test_no_session_and_invalid_session(self):
        for path in ["/v1/me", "/v1/projects/" + uid(3)]:
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.get(path, "invalid").status_code, 401)

    def test_project_lists_and_roles(self):
        for role, count in [("pm", 4), ("member", 1)]:
            me = self.get("/v1/me", role)
            self.assertEqual(me.json()["projects"], [{"id": uid(3), "name": "Project A", "role": role}])
            response = self.get("/v1/projects/" + uid(3), role)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            data = response.json()
            self.assertEqual(data["role"], role)
            self.assertEqual(len(data["teams"]), count)
            if role == "member":
                self.assertEqual(data["teams"][0]["name"], "Development")
        self.assertEqual(self.calls, ["/auth/v1/user", "/rest/v1/project_memberships"] * 4)

    def test_hidden_and_unknown_are_indistinguishable(self):
        for role in ["pm", "member"]:
            for project in [uid(4), uid(500), "invalid-uuid"]:
                r = self.get("/v1/projects/" + project, role)
                self.assertEqual((r.status_code, r.json()), (404, {"detail": "Project not found"}))

    def test_revocation_applies_immediately(self):
        for role in ["pm", "member"]:
            path = "/v1/projects/" + uid(3)
            self.assertEqual(self.get(path, role).status_code, 200)
            self.active = False
            self.assertEqual(self.get(path, role).status_code, 404)
            self.assertEqual(self.get("/v1/me", role).json()["projects"], [])
            self.active = True

    def test_failed_upstream_hides_details(self):
        for token in ["down", "timeout"]:
            r = self.get("/v1/me", token)
            self.assertEqual((r.status_code, r.json()), (503, {"detail": "Project service unavailable"}))

    def test_post_routes(self):
        paths = [r.path for r in self.api.routes if "POST" in r.methods]
        self.assertEqual(paths, ["/v1/projects/{project_id}/" + suffix
                                 for suffix in ("prds", "tasks/plan", "tasks", "tasks/{task_id}/progress")])
        path = f"/v1/projects/{uid(3)}/prds"
        self.assertEqual(self.get(path, "member").status_code, 404)
        response = self.client.post(path, headers={"Authorization": "Bearer member"},
                                    json={"action": "generate", "brief": "Test"})
        self.assertEqual(response.status_code, 404)

    def test_direct_team_tasks(self):
        self.batch = None
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(drafts, "DATABASE", Path(folder) / "tasks.db"))
        path = f"/v1/projects/{uid(3)}/tasks"
        pm = {"Authorization": "Bearer pm"}
        member = {"Authorization": "Bearer member"}
        items = [dict(team=name, title="Reset link", description="Support password reset",
                      acceptance=["Expired links are refused."]) for name in ("Development", "Testing")]
        body = dict(brief="Build and test reset links", request_id=uid(8), tasks=items)
        self.assertEqual(self.client.post(path, headers=member, json=body).status_code, 404)
        self.assertEqual(self.client.post(path + "/plan", headers=member,
                                         json={"brief": "test"}).status_code, 404)
        with patch.object(drafts, "generate") as generate:
            from backend.app.tasks import Plan
            generate.return_value = Plan(tasks=items)
            plan = self.client.post(path + "/plan", headers=pm, json={"brief": body["brief"]})
            self.assertEqual(plan.json()["tasks"], items)
            self.assertEqual(self.get(path, "pm").json(), [])
        first = self.client.post(path, headers=pm, json=body)
        self.assertEqual(len(first.json()), 2)
        self.assertEqual(first.json(), self.client.post(path, headers=pm, json=body).json())
        self.assertEqual(self.client.post(path, headers=pm, json=dict(body, tasks=items[:1])).status_code, 409)
        self.assertEqual([row["team"] for row in self.get(path, "member").json()], ["Development"])
        self.assertEqual(self.get(path.replace(uid(3),uid(4)), "pm").status_code, 404)
        self.assertEqual(self.get(path.replace("/tasks", "/prds"), "pm").json(), [])
        self.active = False
        self.assertEqual(self.get(path, "member").status_code, 404)

    def test_prd_versions_approval_and_revocation(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(drafts, "DATABASE", Path(folder) / "test.db"))
        path = f"/v1/projects/{uid(3)}/prds"
        headers = {"Authorization": "Bearer pm"}
        draft = drafts.Document(title="Search", summary="Search by name", requirements=[{
            "title": "Filter", "outcome": "Show matches", "acceptance": ["Matching names appear."],
            "proposals": [{"team": "Development", "task": "Filter by name"}],
        }])

        def submit(**data):
            return self.client.post(path, headers=headers, json=data)

        with patch.object(drafts, "generate", return_value=draft):
            first = submit(action="generate", brief="Find a project").json()
        change = dict(brief=first["brief"], version=1, document_id=first["document_id"],
                      draft=first["draft"], selected=["Development"])
        self.assertEqual(submit(action="edit", **change).status_code, 200)
        self.assertEqual(submit(action="approve", **change).status_code, 409)
        change["version"] = 2
        self.assertEqual(submit(action="approve", **change).json()["selected"], ["Development"])
        self.assertEqual(submit(action="approve", **change).status_code, 409)
        self.assertEqual(len(self.get(path, "pm").json()), 3)
        self.active = False
        self.assertEqual(self.get(path, "pm").status_code, 404)

    def test_setup_check_redacts_values(self):
        report = "\n".join(checklist({"CLOUDFLARE_API_TOKEN": "secret", "BGE_REVISION": "secret"}))
        self.assertNotIn("secret", report)
        self.assertIn("CLOUDFLARE_ACCOUNT_ID", report)
        self.assertIn("BGE_CACHE_DIR", report)
        self.assertNotIn("test-key", repr(self.settings))


if __name__ == "__main__":
    unittest.main()
