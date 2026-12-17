"""Print private SQL for the one-time local task import. Never commit the output."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "reports/private/reviews.sqlite3"
MIGRATION = ROOT / "supabase/migrations/202612170002_team_tasks.sql"


def local_batches():
    if not DATABASE.exists():
        return []
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("begin")
        if not db.execute("select 1 from sqlite_master where name='batches'").fetchone():
            return []
        result = []
        for project, owner, request, payload in db.execute("select * from batches"):
            data = json.loads(payload)
            rows = db.execute("""select id, team_id, created_at, content from team_tasks
                                 where project=? and owner=? and request_id=? order by rowid""",
                              (project, owner, request)).fetchall()
            if not rows or [json.loads(row[3]) for row in rows] != data["tasks"]:
                raise ValueError("Local batch is incomplete. Check the SQLite backup.")
            tasks = []
            for identifier, team, created, content in rows:
                item = json.loads(content)
                item.pop("team")
                tasks.append(dict(item, team_id=team, id=identifier, created_at=created))
            result.append(dict(project=project, owner=owner, request=request,
                               brief=data["brief"], tasks=tasks))
        return result


def setup_sql():
    migration = MIGRATION.read_text().removesuffix("commit;\n")
    tag = "$pilot_" + uuid4().hex + "$"
    data = json.dumps(local_batches(), ensure_ascii=False)
    block = "$import_" + uuid4().hex + "$"
    return migration + f"""
-- Private local snapshot. Abort on conflicting data or a missing project manager.
do {block}
declare
    batch jsonb;
    task jsonb;
    ordinal integer;
    destination uuid;
    project uuid;
    manager uuid;
    items jsonb;
begin
    for batch in select value from jsonb_array_elements({tag}{data}{tag}::jsonb) loop
        project := (batch->>'project')::uuid;
        manager := (batch->>'owner')::uuid;
        if not exists(select 1 from public.project_memberships pm
                      where pm.project_id=project and pm.user_id=manager and pm.role='pm') then
            raise exception 'Local PM membership missing in destination project';
        end if;
        select jsonb_agg(value - 'id' - 'created_at' order by ordinality) into items
            from jsonb_array_elements(batch->'tasks') with ordinality;
        insert into public.task_batches(project_id,created_by,request_id,brief,request_items,created_at)
        values (project,manager,(batch->>'request')::uuid,batch->>'brief',items,
                (batch->'tasks'->0->>'created_at')::timestamptz)
        on conflict (project_id,created_by,request_id) do nothing;
        select id into strict destination from public.task_batches
            where project_id=project and created_by=manager and request_id=(batch->>'request')::uuid
            and brief=batch->>'brief' and request_items=items;
        ordinal := 0;
        for task in select value from jsonb_array_elements(batch->'tasks') loop
            ordinal := ordinal + 1;
            insert into public.team_tasks(id,project_id,batch_id,team_id,position,title,description,acceptance,created_at)
            values ((task->>'id')::uuid,project,destination,(task->>'team_id')::uuid,ordinal,
                task->>'title',task->>'description',array(select jsonb_array_elements_text(task->'acceptance')),
                (task->>'created_at')::timestamptz)
            on conflict (id) do nothing;
            if not exists(select 1 from public.team_tasks t where t.id=(task->>'id')::uuid
                and t.batch_id=destination and t.position=ordinal and t.team_id=(task->>'team_id')::uuid
                and t.created_at=(task->>'created_at')::timestamptz and t.title=task->>'title'
                and t.description=task->>'description' and to_jsonb(t.acceptance)=task->'acceptance') then
                raise exception 'Task conflicts with existing data';
            end if;
        end loop;
    end loop;
end {block};
commit;
select (select count(*) from public.task_batches) as saved_requests,
       (select count(*) from public.team_tasks) as saved_tasks;
"""


if __name__ == "__main__":
    print(setup_sql())
