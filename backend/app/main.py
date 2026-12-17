"""Project context and PM review. Every data query uses the signed-in user's JWT."""
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID, uuid4

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ValidationError

from .settings import Settings
from . import drafts, tasks


class Team(BaseModel):
    id: UUID
    name: str


class Project(BaseModel):
    id: UUID
    name: str
    role: Literal["pm", "member"]


class ProjectContext(Project):
    teams: list[Team]


class Profile(BaseModel):
    id: UUID
    projects: list[Project]


def unavailable():
    return HTTPException(503, "Project service unavailable")


def unauthenticated():
    return HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Bearer"})


def hidden():
    return HTTPException(404, "Project not found")


class Session:
    def __init__(self, client: httpx.AsyncClient, settings: Settings, token: str):
        self.client = client
        self.url = settings.url
        self.headers = {"apikey": settings.key, "Authorization": f"Bearer {token}"}

    async def read(self, path, params=None):
        return await self.request(path, params=params)

    async def request(self, path, *, params=None, body=None):
        try:
            response = await self.client.request(
                "POST" if body is not None else "GET",
                self.url + path, headers=self.headers, params=params, json=body
            )
            if response.status_code == 401 or (
                path == "/auth/v1/user" and response.status_code in (400, 403)
            ):
                raise unauthenticated()
            if path.endswith("/advance_team_task"):
                if response.status_code == 409:
                    raise HTTPException(409, "Task changed. Review the latest activity and try again.")
                if response.status_code == 400:
                    raise HTTPException(422, "Enter a valid reason or comment.")
                if response.status_code == 403:
                    raise HTTPException(403, "This action is unavailable for your role or task status.")
            if response.status_code == 409:
                raise HTTPException(409, "This request conflicts with saved data. Refresh the board.")
            if response.status_code == 403:
                raise hidden()
            if response.status_code == 404 and path.startswith("/rest/v1/"):
                raise HTTPException(503, "Supabase schema unavailable. Check the project migrations.")
            if body is not None and response.status_code == 400:
                raise HTTPException(422, "Check team assignments and task fields.")
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise unavailable() from error

    async def memberships(self, project_id: UUID | None = None):
        # Embed the project and its RLS-filtered teams in the membership read.
        # Role, membership and visible teams then come from one database snapshot.
        columns = "id,name,teams(id,name)" if project_id else "id,name"
        params = {"select": f"role,projects!inner({columns})", "user_id": f"eq.{self.user_id}"}
        if project_id:
            params["project_id"] = f"eq.{project_id}"
        rows = await self.read("/rest/v1/project_memberships", params)
        model = ProjectContext if project_id else Project
        try:
            return [model.model_validate({**row["projects"], "role": row["role"]}) for row in rows]
        except (KeyError, TypeError, ValidationError) as error:
            raise unavailable() from error


async def authenticate(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
):
    if not credentials:
        raise unauthenticated()
    settings = request.app.state.settings
    if not settings.url or not settings.key:
        raise unavailable()
    session = Session(request.app.state.client, settings, credentials.credentials)
    user = await session.read("/auth/v1/user")
    try:
        session.user_id = UUID(user["id"])
    except (KeyError, ValueError, AttributeError, TypeError) as error:
        raise unavailable() from error
    return session


CurrentSession = Annotated[Session, Depends(authenticate)]


def create_app(settings: Settings | None = None, *, transport=None):
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(timeout=8, transport=transport) as client:
            app.state.client = client
            yield

    api = FastAPI(title="Pilot", lifespan=lifespan)
    api.state.settings = settings
    api.add_middleware(
        CORSMiddleware, allow_origins=[settings.origin], allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @api.middleware("http")
    async def no_cache(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @api.get("/health")
    async def health():
        return {"status": "ok"}

    @api.get("/v1/me")
    async def me(session: CurrentSession) -> Profile:
        projects = await session.memberships()
        return Profile(id=session.user_id, projects=sorted(projects, key=lambda p: p.name))

    @api.get("/v1/projects/{project_id}")
    async def project(project_id: str, session: CurrentSession) -> ProjectContext:
        try:
            target = UUID(project_id)
        except ValueError:
            raise hidden() from None
        rows = await session.memberships(target)
        if not rows or rows[0].id != target:
            raise hidden()
        context = rows[0]
        context.teams.sort(key=lambda t: t.name)
        return context

    async def pm_context(project_id, session):
        context = await project(project_id, session)
        if context.role != "pm":
            raise hidden()
        return context

    @api.get("/v1/projects/{project_id}/prds")
    async def versions(project_id: str, session: CurrentSession):
        context = await pm_context(project_id, session)
        return drafts.history(session.user_id, context.id)

    @api.post("/v1/projects/{project_id}/prds")
    async def review(project_id: str, change: drafts.Change, session: CurrentSession):
        context = await pm_context(project_id, session)
        draft = change.draft
        if change.action == "generate":
            draft = await drafts.generate(change.brief, [team.name for team in context.teams])
            context = await pm_context(project_id, session)
        if not draft:
            raise HTTPException(422, "A saved document is required.")
        allowed = {team.name for team in context.teams}
        if any(p.team not in allowed for item in draft.requirements for p in item.proposals):
            raise HTTPException(422, "The proposal references an unavailable team. Revise the request.")
        return drafts.record(session.user_id, context.id, change, draft)

    @api.get("/v1/projects/{project_id}/tasks")
    async def board(project_id: str, session: CurrentSession):
        return await tasks.board(session, await project(project_id, session))

    @api.post("/v1/projects/{project_id}/tasks/plan")
    async def plan(project_id: str, body: tasks.Request, session: CurrentSession):
        context = await pm_context(project_id, session)
        result = await drafts.generate(body.brief, [team.name for team in context.teams], tasks.Plan)
        context = await pm_context(project_id, session)
        tasks.validate_teams(result.tasks, context)
        if not result.tasks and not result.questions:
            raise HTTPException(502, "No tasks returned. Add more detail and try again.")
        return dict(result.model_dump(), request_id=str(uuid4()))

    @api.post("/v1/projects/{project_id}/tasks")
    async def publish(project_id: str, body: tasks.Batch, session: CurrentSession):
        context = await pm_context(project_id, session)
        return await tasks.create(body, session, context)

    @api.get("/v1/projects/{project_id}/tasks/{task_id}/events")
    async def activity(project_id: str, task_id: UUID, session: CurrentSession):
        context = await project(project_id, session)
        rows = await session.read("/rest/v1/task_events", {
            "select": "revision,actor_name,action,status,note,created_at,team_tasks!inner(project_id)",
            "team_tasks.project_id": "eq." + str(context.id),
            "task_id": "eq." + str(task_id), "order": "revision.desc",
        })
        return rows

    @api.post("/v1/projects/{project_id}/tasks/{task_id}/progress")
    async def progress(project_id: str, task_id: UUID, body: tasks.Progress, session: CurrentSession):
        context = await project(project_id, session)
        note = body.note.strip()
        if not note and body.action in ("block", "changes", "reopen", "comment"):
            raise HTTPException(422, "Enter a reason or comment.")
        await session.request("/rest/v1/rpc/advance_team_task", body={
            "p_project": str(context.id), "p_task": str(task_id),
            "p_revision": body.revision, "p_action": body.action, "p_note": note,
        })
        return await tasks.board(session, context)

    return api


app = create_app()
