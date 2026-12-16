"""Read-only project context. Every data query uses the signed-in user's JWT."""
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ValidationError

from .settings import Settings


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
        try:
            response = await self.client.get(
                self.url + path, headers=self.headers, params=params
            )
            if response.status_code == 401 or (
                path == "/auth/v1/user" and response.status_code in (400, 403)
            ):
                raise unauthenticated()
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
        CORSMiddleware, allow_origins=[settings.origin], allow_methods=["GET"],
        allow_headers=["Authorization"],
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

    return api


app = create_app()
