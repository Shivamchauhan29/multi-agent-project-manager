import unittest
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

    def test_no_write_endpoints(self):
        self.assertTrue(all(set(r.methods) <= {"GET", "HEAD"} for r in self.api.routes))

    def test_setup_check_redacts_values(self):
        report = "\n".join(checklist({"CLOUDFLARE_API_TOKEN": "secret", "BGE_REVISION": "secret"}))
        self.assertNotIn("secret", report)
        self.assertIn("CLOUDFLARE_ACCOUNT_ID", report)
        self.assertIn("BGE_CACHE_DIR", report)
        self.assertNotIn("test-key", repr(self.settings))


if __name__ == "__main__":
    unittest.main()
