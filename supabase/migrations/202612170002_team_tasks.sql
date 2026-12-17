-- Apply after 202612170001_project_context.sql in the Pilot project.
begin;

create table if not exists public.task_batches (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references public.projects(id) on delete cascade,
    created_by uuid not null,
    request_id uuid not null,
    brief text not null check (length(btrim(brief)) between 1 and 12000),
    request_items jsonb not null check (jsonb_typeof(request_items) = 'array'
        and jsonb_array_length(request_items) between 1 and 30),
    created_at timestamptz not null default now(),
    unique(project_id, created_by, request_id),
    unique(project_id, id)
);

create table if not exists public.team_tasks (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null,
    batch_id uuid not null,
    team_id uuid not null,
    position integer not null check (position between 1 and 30),
    title text not null check (length(btrim(title)) between 1 and 2000),
    description text not null check (length(btrim(description)) between 1 and 2000),
    acceptance text[] not null check (cardinality(acceptance) between 1 and 12),
    created_at timestamptz not null default now(),
    foreign key (project_id, batch_id) references public.task_batches(project_id, id) on delete cascade,
    foreign key (project_id, team_id) references public.teams(project_id, id) on delete cascade,
    unique(batch_id, position)
);

create index if not exists task_queue_by_project on public.team_tasks
    (project_id, created_at desc, batch_id, position);
create index if not exists tasks_by_team on public.team_tasks(project_id, team_id);
alter table public.task_batches enable row level security;
alter table public.team_tasks enable row level security;
revoke all on public.task_batches, public.team_tasks from public, anon, authenticated;
grant select on public.task_batches, public.team_tasks to authenticated;

drop policy if exists private_batch on public.task_batches;
create policy private_batch on public.task_batches for select to authenticated
using (created_by = (select auth.uid()) and exists (
    select 1 from public.project_memberships pm where pm.project_id = task_batches.project_id
    and pm.user_id = (select auth.uid()) and pm.role = 'pm'
));

-- The existing teams policy checks both project membership and team visibility.
drop policy if exists visible_team_tasks on public.team_tasks;
create policy visible_team_tasks on public.team_tasks for select to authenticated
using (exists (select 1 from public.teams t where t.project_id = team_tasks.project_id
               and t.id = team_tasks.team_id));

create or replace function public.publish_task_batch(
    p_project_id uuid, p_request_id uuid, p_brief text, p_items jsonb
) returns uuid language plpgsql security definer set search_path = ''
as $publish$
declare
    actor uuid := auth.uid();
    saved uuid;
    item jsonb;
    ordinal integer := 0;
begin
    perform 1 from public.project_memberships pm where pm.project_id = p_project_id
        and pm.user_id = actor and pm.role = 'pm' for share;
    if not found then
        raise exception 'PM membership required' using errcode = '42501';
    end if;

    insert into public.task_batches(project_id, created_by, request_id, brief, request_items)
    values (p_project_id, actor, p_request_id, p_brief, p_items)
    on conflict (project_id, created_by, request_id) do nothing returning id into saved;
    if saved is null then
        select id into saved from public.task_batches
        where project_id = p_project_id and created_by = actor and request_id = p_request_id
          and brief = p_brief and request_items = p_items;
        if saved is null then
            raise exception 'Request was already saved with different content' using errcode = '23505';
        end if;
        return saved;
    end if;

    for item in select value from jsonb_array_elements(p_items) loop
        ordinal := ordinal + 1;
        if jsonb_typeof(item->'title') is distinct from 'string'
           or jsonb_typeof(item->'description') is distinct from 'string'
           or jsonb_typeof(item->'acceptance') is distinct from 'array' then
            raise exception 'Invalid task' using errcode = '22023';
        end if;
        if exists (select 1 from jsonb_array_elements(item->'acceptance') as a(value)
                   where jsonb_typeof(value) <> 'string' or length(btrim(value #>> '{}')) not between 1 and 2000)
        then
            raise exception 'Invalid completion check' using errcode = '22023';
        end if;
        insert into public.team_tasks(project_id, batch_id, team_id, position, title, description, acceptance)
        values (p_project_id, saved, (item->>'team_id')::uuid, ordinal, item->>'title',
                item->>'description', array(select jsonb_array_elements_text(item->'acceptance')));
    end loop;
    return saved;
end $publish$;

revoke all on function public.publish_task_batch(uuid, uuid, text, jsonb) from public, anon, authenticated;
grant execute on function public.publish_task_batch(uuid, uuid, text, jsonb) to authenticated;
notify pgrst, 'reload schema';
commit;
