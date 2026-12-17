"""Exercise Pilot with two real development logins. No database writes or server needed."""
import getpass
import re
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import httpx
from fastapi.testclient import TestClient

from .app.main import create_app
from .app.settings import Settings

A = "20000000-0000-4000-8000-000000000001"
B = "20000000-0000-4000-8000-000000000002"
UNKNOWN = "00000000-0000-0000-0000-000000000000"
TEAMS = ["Development", "Design", "Testing", "Social Media"]
REPORTS = Path(__file__).resolve().parents[1] / "reports" / "phase-1"


class CheckFailed(Exception):
    """Only use fixed, redacted messages in the report."""


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def check_table(response, table):
    if response.status_code != 404:
        expect(response, 200, "Supabase " + table)
        return
    # Do not print provider messages, raw bodies, request headers or session data.
    try:
        body = response.json()
    except ValueError:
        body = None
    code = body.get("code") if isinstance(body, dict) else None
    if code in ("PGRST205", "42P01"):
        raise CheckFailed(
            f"Supabase HTTP 404 ({code}) | public.{table} unavailable. "
            "Run python3 supabase/setup.py | pbcopy and paste into the project SQL Editor."
        )
    raise CheckFailed(
        f"Supabase HTTP 404 | /rest/v1/{table} unavailable. "
        "Check the project URL, Data API and exposed public schema."
    )


def expect(response, status, label):
    require(response.status_code == status, f"{label} expected HTTP {status}, got {response.status_code}")


@contextmanager
def login(client, email, password):
    result = client.post("/auth/v1/token", params={"grant_type": "password"},
                         json={"email": email, "password": password})
    expect(result, 200, "Sign-in. Check the test account, confirmation and password.")
    data = result.json()
    headers = {"Authorization": "Bearer " + data["access_token"]}
    try:
        require(data["user"]["email"] == email, "Unexpected account")
        yield str(UUID(data["user"]["id"])), headers
    finally:
        logged_out = client.post("/auth/v1/logout", params={"scope": "local"}, headers=headers)
        require(logged_out.status_code in (200, 204), "Could not sign out the test session")


def check_account(api, db, uid, headers, role):
    def rows(table, columns):
        # No membership filters. Database policies alone must restrict these results.
        result = db.get("/rest/v1/" + table, headers=headers, params={"select": columns})
        check_table(result, table)
        return result.json()

    def read(path, status=200):
        result = api.get(path, headers=headers)
        expect(result, status, "FastAPI " + path)
        return result.json()

    project = {"id": A, "name": "Project A"}
    membership = {"project_id": A, "user_id": uid, "role": role}
    teams = [
        {"id": f"30000000-0000-4000-8000-{i:012d}", "name": name}
        for i, name in enumerate(TEAMS if role == "pm" else TEAMS[:1], 1)
    ]
    assigned = [] if role == "pm" else [
        {"project_id": A, "team_id": teams[0]["id"], "user_id": uid}
    ]
    require(rows("projects", "id,name") == [project], "Unexpected project visibility")
    require(rows("project_memberships", "project_id,user_id,role") == [membership],
            "Unexpected project memberships")
    require(rows("team_memberships", "project_id,team_id,user_id") == assigned,
            "Unexpected team memberships")
    visible = sorted(rows("teams", "id,name,project_id"), key=lambda team: team["id"])
    require(visible == [dict(team, project_id=A) for team in teams], "Unexpected team visibility")
    project["role"] = role
    require(read("/v1/me") == {"id": uid, "projects": [project]}, "Incorrect API profile")
    expected = dict(project, teams=sorted(teams, key=lambda team: team["name"]))
    require(read("/v1/projects/" + A) == expected, "Incorrect API project or teams")
    hidden = read("/v1/projects/" + B, 404)
    require(hidden == read("/v1/projects/" + UNKNOWN, 404), "Inconsistent hidden project response")
    return len(teams)


def verify(settings, prompt, report, transport=None):
    require(re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", settings.url)
            and settings.key.startswith("sb_publishable_"),
            "Check SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in backend/.env")
    app = create_app(settings, transport=transport)
    with TestClient(app) as api, httpx.Client(
        base_url=settings.url, headers={"apikey": settings.key}, timeout=10, transport=transport
    ) as db:
        expect(api.get("/health"), 200, "Health")
        for path in ("/v1/me", "/v1/projects/" + A, "/v1/projects/" + B):
            expect(api.get(path), 401, "Signed-out access")
        report("PASS signed out | profile and both projects returned 401")
        expect(db.get("/auth/v1/settings"), 200, "Supabase Auth configuration")
        for role in ("pm", "member"):
            email = role + "@example.test"
            report("Checking " + role)
            with login(db, email, prompt(f"Password for {email}: ")) as (uid, headers):
                count = check_account(api, db, uid, headers, role)
            report(f"PASS {role} | Project A only | {count} team(s) | Project B hidden in Supabase and API")


def main():
    if not sys.stdin.isatty():
        print("Run in an interactive terminal. Passwords are entered locally with echo off.")
        return 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"access-{stamp}.txt"
    with path.open("x") as log:
        def report(line):
            print(line)
            print(line, file=log, flush=True)

        report(f"Pilot hosted access check | {stamp} | FastAPI in process")
        try:
            verify(Settings.from_env(), getpass.getpass, report)
        except CheckFailed as error:
            report("FAIL " + str(error))
        except httpx.HTTPError:
            report("FAIL Could not reach Supabase. Check network access and the project URL.")
        except (ValueError, TypeError, KeyError):
            report("FAIL Unexpected response from the project service.")
        except (EOFError, KeyboardInterrupt):
            report("STOP Check interrupted.")
        else:
            report("PASS Both development sessions verified. Browser and revocation checks remain separate.")
            return 0
        finally:
            print("Report saved to", path)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
