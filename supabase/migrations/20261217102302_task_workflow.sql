begin;
alter table public.team_tasks
    add column if not exists status text not null default 'todo'
        check (status in ('todo','in_progress','blocked','review','done')),
    add column if not exists assignee_id uuid,
    add column if not exists assignee_name text,
    add column if not exists revision integer not null default 0,
    add column if not exists blocker text;

create table if not exists public.task_events (
    task_id uuid not null references public.team_tasks(id) on delete cascade,
    revision integer not null,
    actor_id uuid not null,
    actor_name text not null,
    action text not null,
    status text not null,
    note text not null default '',
    created_at timestamptz not null default clock_timestamp(),
    primary key(task_id, revision)
);
alter table public.task_events enable row level security;
revoke all on public.task_events from public, anon, authenticated;
grant select on public.task_events to authenticated;
drop policy if exists visible_activity on public.task_events;
create policy visible_activity on public.task_events for select to authenticated
using (exists (select 1 from public.team_tasks t where t.id = task_events.task_id));

create or replace function public.record_task_creation()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
    insert into public.task_events(task_id,revision,actor_id,actor_name,action,status,created_at)
    select new.id,0,b.created_by,coalesce(nullif(split_part(u.email,'@',1),''),'PM'),
           'created','todo',new.created_at
    from public.task_batches b left join auth.users u on u.id=b.created_by
    where b.id=new.batch_id;
    return new;
end $$;
revoke all on function public.record_task_creation() from public, anon, authenticated;
drop trigger if exists task_created on public.team_tasks;
create trigger task_created after insert on public.team_tasks
    for each row execute function public.record_task_creation();

insert into public.task_events(task_id,revision,actor_id,actor_name,action,status,created_at)
select t.id,0,b.created_by,coalesce(nullif(split_part(u.email,'@',1),''),'PM'),
       'created','todo',t.created_at
from public.team_tasks t join public.task_batches b on b.id=t.batch_id
left join auth.users u on u.id=b.created_by
on conflict (task_id, revision) do nothing;

create or replace function public.advance_team_task(
    p_project uuid, p_task uuid, p_revision integer, p_action text, p_note text
) returns integer language plpgsql security definer set search_path = '' as $$
declare
    actor uuid := auth.uid();
    who text;
    manager boolean;
    mine boolean;
    t public.team_tasks%rowtype;
    msg text := btrim(coalesce(p_note,''), E' \t\r\n');
begin
    select m.role='pm' into manager from public.project_memberships m
    where m.project_id=p_project and m.user_id=actor for share;
    if not found then raise exception 'Access denied' using errcode='42501'; end if;
    select * into t from public.team_tasks where project_id=p_project and id=p_task for update;
    if not found then raise exception 'Access denied' using errcode='42501'; end if;
    if not manager then
        perform 1 from public.team_memberships m where m.project_id=p_project
            and m.team_id=t.team_id and m.user_id=actor for share;
        if not found then raise exception 'Access denied' using errcode='42501'; end if;
    end if;
    if p_revision is distinct from t.revision then
        raise exception 'Task changed' using errcode='PT409';
    end if;
    select coalesce(nullif(split_part(email,'@',1),''),'User') into who from auth.users where id=actor;
    mine := coalesce(t.assignee_id=actor,false);
    if length(msg)>2000 or (p_action in ('block','reopen','changes','comment') and msg='') then
        raise exception 'Enter a reason or comment' using errcode='22023';
    end if;
    case
        when p_action='claim' and not manager and t.status='todo' and t.assignee_id is null then
            t.assignee_id:=actor;
            t.assignee_name:=who;
            t.status:='in_progress';
        when p_action='release' and (mine or manager) and t.status in ('in_progress','blocked','review') then
            t.assignee_id:=null;
            t.assignee_name:=null;
            t.status:='todo';
        when p_action='block' and mine and t.status='in_progress' then
            t.status:='blocked';
        when p_action='resume' and (mine or manager) and t.status='blocked' then
            t.status:='in_progress';
        when p_action='submit' and mine and t.status='in_progress' then
            t.status:='review';
        when p_action='changes' and manager and t.status='review' then
            t.status:='in_progress';
        when p_action='complete' and manager and t.status='review' then
            t.status:='done';
        when p_action='reopen' and manager and t.status='done' then
            t.status:='in_progress';
        when p_action='comment' then null;
        else raise exception 'Action unavailable' using errcode='42501';
    end case;
    update public.team_tasks set status=t.status, assignee_id=t.assignee_id,
        assignee_name=t.assignee_name, revision=t.revision+1,
        blocker=case when p_action='block' then msg when t.status='blocked' then t.blocker end
    where id=t.id;
    insert into public.task_events(task_id,revision,actor_id,actor_name,action,status,note)
    values(t.id,t.revision+1,actor,who,p_action,t.status,msg);
    return t.revision+1;
end $$;
revoke all on function public.advance_team_task(uuid,uuid,integer,text,text) from public, anon, authenticated;
grant execute on function public.advance_team_task(uuid,uuid,integer,text,text) to authenticated;
notify pgrst, 'reload schema';
commit;
select count(*) as tasks, count(*) filter(where status='todo') as to_do,
       (select count(*) from public.task_events where revision=0) as creation_records
from public.team_tasks;
