"""Versioned, private PM review records for a local Pilot installation."""
import asyncio
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "reports/private/reviews.sqlite3"
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Proposal(Strict):
    team: Text
    task: Text


class Requirement(Strict):
    title: Text
    outcome: Text
    acceptance: list[Text] = Field(min_length=1)
    dependencies: list[Text] = []
    proposals: list[Proposal] = Field(min_length=1)


class Document(Strict):
    title: Text
    summary: Text
    requirements: list[Requirement] = Field(min_length=1, max_length=24)
    exclusions: list[Text] = []
    questions: list[Text] = []


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["generate", "edit", "approve", "reject"]
    brief: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
    document_id: UUID | None = None
    version: int = Field(default=0, ge=0)
    draft: Document | None = None
    selected: list[Text] = []


def database():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=5)
    db.execute("""create table if not exists reviews (
        owner text, project text, document text, version integer, payload text,
        primary key(owner, project, document, version))""")
    return db


def history(owner, project):
    with closing(database()) as db:
        rows = db.execute("""select payload from reviews where owner=? and project=?
                             order by rowid desc""", (str(owner), str(project)))
        return [json.loads(row[0]) for row in rows]


def record(owner, project, change, draft):
    identifier = str(change.document_id or uuid4())
    key = (str(owner), str(project), identifier)
    with closing(database()) as db, db:
        db.execute("begin immediate")
        row = db.execute("""select payload from reviews where owner=? and project=? and document=?
                            order by version desc limit 1""", key).fetchone()
        previous = json.loads(row[0]) if row else None
        if (previous is None and (change.document_id or change.version or change.action != "generate")) or (
            previous and previous["version"] != change.version
        ):
            raise HTTPException(409, "Refresh to review the latest version.")
        if previous and change.action != "generate" and change.brief != previous["brief"]:
            raise HTTPException(409, "Generate a new draft for the revised request.")
        if change.action in ("approve", "reject"):
            if previous["draft"] != draft.model_dump() or previous["action"] in ("reject", "approve"):
                raise HTTPException(409, "Review the saved draft before deciding.")
        teams = {p.team for item in draft.requirements for p in item.proposals}
        if change.action == "approve" and (
            draft.questions or not change.selected or not set(change.selected) <= teams
        ):
            raise HTTPException(422, "Resolve questions and select proposed teams.")
        payload = dict(document_id=identifier, version=change.version + 1, brief=change.brief,
                       draft=draft.model_dump(), action=change.action,
                       selected=change.selected if change.action == "approve" else [],
                       reviewer=str(owner), saved_at=datetime.now(timezone.utc).isoformat())
        db.execute("insert into reviews values (?,?,?,?,?)", (*key, payload["version"], json.dumps(payload)))
        return payload


async def generate(brief, teams, schema=Document):
    python = ROOT / ".venv-cloudflare/bin/python"
    if not python.exists():
        raise HTTPException(503, "Install the Cloudflare environment.")
    process = await asyncio.create_subprocess_exec(
        str(python), "-B", "-m", "backend.head_agent", cwd=ROOT,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        data = json.dumps({"brief": brief, "teams": teams, "tasks": schema is not Document}).encode()
        output, _ = await asyncio.wait_for(process.communicate(data), timeout=45)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        raise HTTPException(504, "The Head Agent timed out. Try a shorter request.")
    if process.returncode == 3:
        raise HTTPException(429, "Cloudflare limit reached. Try again later.")
    if process.returncode:
        raise HTTPException(503, "Head Agent unavailable. Check Cloudflare access or retry.")
    try:
        return schema.model_validate_json(output)
    except ValidationError:
        raise HTTPException(502, "The response was incomplete. Refine the request and try again.")
