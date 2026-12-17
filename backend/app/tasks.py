"""Team queues created directly from a PM request."""
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator

from .drafts import Strict, Text


class Request(BaseModel):
    brief: str = Field(min_length=1, max_length=12000)

    @field_validator("brief")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Enter a request")
        return value.strip()


class Task(Strict):
    team: Text
    title: Text
    description: Text
    acceptance: list[Text] = Field(min_length=1, max_length=12)


class Plan(Strict):
    tasks: list[Task] = Field(max_length=30)
    questions: list[Text] = []


class Progress(Strict):
    revision: int = Field(ge=0)
    action: Literal["claim", "block", "resume", "release", "submit", "complete",
                    "changes", "reopen", "comment"]
    note: str = Field(default="", max_length=2000)


class Batch(Request):
    request_id: UUID
    tasks: list[Task] = Field(min_length=1, max_length=30)


def validate_teams(items, context):
    names = {team.name for team in context.teams}
    if any(item.team not in names for item in items):
        raise HTTPException(422, "Choose a team in this project.")
    if len({(item.team, item.title.casefold()) for item in items}) != len(items):
        raise HTTPException(422, "Give each task in a team a distinct title.")


async def create(batch, session, context):
    validate_teams(batch.tasks, context)
    ids = {team.name: str(team.id) for team in context.teams}
    items = [dict(task.model_dump(exclude={"team"}), team_id=ids[task.team])
             for task in batch.tasks]
    await session.request("/rest/v1/rpc/publish_task_batch", body={
        "p_project_id": str(context.id), "p_request_id": str(batch.request_id),
        "p_brief": batch.brief, "p_items": items,
    })
    return await board(session, context)


async def board(session, context):
    teams = {str(team.id): team.name for team in context.teams}
    result = []
    offset = 0
    while True:
        rows = await session.read("/rest/v1/team_tasks", {
            "project_id": "eq." + str(context.id),
            "select": "*",
            "order": "created_at.desc,batch_id.asc,position.asc",
            "limit": "500", "offset": str(offset),
        })
        for row in rows:
            team = teams.get(row.pop("team_id"))
            if team:
                row.pop("project_id", None)
                row.pop("batch_id", None)
                row.pop("position", None)
                result.append(dict(row, team=team))
        if len(rows) < 500:
            return result
        offset += len(rows)
