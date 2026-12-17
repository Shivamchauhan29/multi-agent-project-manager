import json
import unittest

import httpx

from backend.app.settings import Settings
from backend.check_access import CheckFailed, verify


class AccessCheckTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings("https://fixture.supabase.co", "sb_publishable_fake")
        self.log = []
        self.signouts = []
        self.project = {"id": "20000000-0000-4000-8000-000000000001", "name": "Project A"}
        self.scenario = "normal"

    def service(self, request):
        path = request.url.path
        self.assertEqual(request.headers["apikey"], self.settings.key)
        if path == "/auth/v1/settings":
            return httpx.Response(200, json={})
        if path == "/auth/v1/token":
            self.assertEqual(request.method, "POST")
            credentials = json.loads(request.content)
            self.assertEqual(credentials["password"], "dummy-secret")
            if self.scenario == "bad-password":
                return httpx.Response(400, text="dummy-secret")
            email = credentials["email"]
            role = email.split("@")[0]
            return httpx.Response(200, json={"access_token": "fixture-" + role,
                                  "user": {"id": self.uid(role), "email": email}})

        auth = request.headers["authorization"]
        self.assertIn(auth, ("Bearer fixture-pm", "Bearer fixture-member"))
        role = auth.split("-")[-1]
        if path == "/auth/v1/logout":
            self.assertEqual(request.url.params["scope"], "local")
            self.signouts.append(role)
            return httpx.Response(204)
        self.assertEqual(request.method, "GET")
        uid = self.uid(role)
        if path == "/auth/v1/user":
            return httpx.Response(200, json={"id": uid})

        if self.scenario == "revoked" or (self.scenario == "stale" and "user_id" not in request.url.params):
            return httpx.Response(200, json=[])

        names = ["Development", "Design", "Testing", "Social Media"]
        teams = [{"id": f"30000000-0000-4000-8000-{n:012d}", "name": name}
                 for n, name in enumerate(names, 1)]
        allowed = teams if role == "pm" else teams[:1]
        project_id = self.project["id"]
        params = request.url.params
        if "user_id" in params:
            self.assertEqual(params["user_id"], "eq." + uid)
            if params.get("project_id", "eq." + project_id) != "eq." + project_id:
                if self.scenario == "project-leak" and params["project_id"].endswith("02"):
                    return httpx.Response(200, json=[{"role": role, "projects": {
                        "name": "Project B", "id": params["project_id"][3:], "teams": []}}])
                return httpx.Response(200, json=[])
            payload = dict(self.project, teams=allowed) if "project_id" in params else self.project
            return httpx.Response(200, json=[{"role": role, "projects": payload}])

        if self.scenario in ("PGRST205", "42P01"):
            return httpx.Response(404, json={"code": self.scenario, "message": "dummy-secret"})
        if self.scenario == "gateway":
            return httpx.Response(404, text="dummy-secret")
        self.assertEqual(set(params.keys()), {"select"})
        rows = {
            "/rest/v1/projects": [self.project],
            "/rest/v1/project_memberships": [{"role": role, "user_id": uid, "project_id": project_id}],
            "/rest/v1/team_memberships": [] if role == "pm" else [
                {"project_id": project_id, "team_id": teams[0]["id"], "user_id": uid}
            ],
            "/rest/v1/teams": [dict(t, project_id=project_id) for t in (
                teams if self.scenario == "team-leak" else allowed
            )],
        }
        return httpx.Response(200, json=rows[path])

    def uid(self, role):
        return "40000000-0000-4000-8000-00000000000" + ("1" if role == "pm" else "2")

    def run_check(self):
        verify(self.settings, lambda _: "dummy-secret", self.log.append, httpx.MockTransport(self.service))

    def test_both_logins_and_redacted_report(self):
        self.run_check()
        self.assertEqual(self.signouts, ["pm", "member"])
        report = "\n".join(self.log)
        self.assertIn("4 team(s)", report)
        self.assertIn("1 team(s)", report)
        for private in ("fixture-", "sb_publishable_", "dummy-secret", "@example.test", self.uid("pm")):
            self.assertNotIn(private, report)

    def test_revocation_uses_one_session_and_requests_restore_even_on_failure(self):
        for state in ("revoked", "normal", "stale"):
            steps = iter([state, "normal"])
            def pause(message):
                self.scenario = next(steps)

            def run():
                verify(self.settings, lambda _: "dummy-secret", self.log.append,
                       httpx.MockTransport(self.service), revocation_pause=pause)

            self.log.clear()
            self.signouts.clear()
            if state != "revoked":
                error = "Supabase still returns" if state == "normal" else "FastAPI profile mismatch"
                with self.assertRaisesRegex(CheckFailed, error):
                    run()
            else:
                run()
            self.assertIn("PASS restored", self.log[-1])
            self.assertEqual(self.signouts, ["member"])

    def test_detects_team_leak_and_signs_out(self):
        self.scenario = "team-leak"
        with self.assertRaisesRegex(CheckFailed, "team visibility"):
            self.run_check()
        self.assertEqual(self.signouts, ["pm", "member"])

    def test_detects_project_leak_and_signs_out(self):
        self.scenario = "project-leak"
        with self.assertRaisesRegex(CheckFailed, "expected HTTP 404"):
            self.run_check()
        self.assertEqual(self.signouts, ["pm"])

    def test_bad_login_does_not_echo_response_body(self):
        self.scenario = "bad-password"
        with self.assertRaisesRegex(CheckFailed, "Sign-in") as error:
            self.run_check()
        self.assertNotIn("dummy-secret", str(error.exception))
        self.assertEqual(self.signouts, [])

    def test_rejects_unexpected_destination_before_asking_for_password(self):
        self.settings = Settings("https://unrelated.example.org", "sb_publishable_test")
        with self.assertRaisesRegex(CheckFailed, "SUPABASE_URL"):
            verify(self.settings, lambda _: self.fail("unexpected prompt"), self.log.append)

    def test_missing_table_hints_without_leaking_provider_text(self):
        for scenario in ("PGRST205", "42P01", "gateway"):
            with self.subTest(scenario=scenario):
                self.scenario = scenario
                self.signouts.clear()
                with self.assertRaises(CheckFailed) as error:
                    self.run_check()
                message = str(error.exception)
                self.assertNotIn("dummy-secret", message)
                self.assertIn("HTTP 404", message)
                if scenario == "gateway":
                    self.assertIn("Data API", message)
                else:
                    self.assertIn(scenario, message)
                    self.assertIn("public.projects", message)
                    self.assertIn("setup.py", message)
                self.assertEqual(self.signouts, ["pm"])
