"""Initialize a fresh Pilot database or refresh the API schema for an existing one."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def setup_sql():
    migration = (ROOT / "migrations/202612170001_project_context.sql").read_text()
    seed = (ROOT / "seed.sql").read_text()
    return f"""-- Pilot development project only. A complete schema is left unchanged.
-- Create both test accounts in Supabase Auth first. No passwords belong in SQL.
begin;

do $pilot$
declare
    present integer;
begin
    select count(*) into present
    from unnest(array['organisations','projects','teams','project_memberships','team_memberships']) as t(name)
    where to_regclass('public.' || t.name) is not null;

    if present = 5 then
        -- Do not reassign existing roles or restore revoked access on a retry.
        return;
    elsif present > 0 then
        raise exception 'Partial Pilot schema (%/5 tables). Check existing migrations before proceeding.', present;
    end if;

    if not exists (select 1 from auth.users where email = 'pm@example.test')
       or not exists (select 1 from auth.users where email = 'member@example.test') then
        raise exception 'Create both Auth users first: pm@example.test and member@example.test';
    end if;

{migration}
{seed}
end $pilot$;

notify pgrst, 'reload schema';
commit;

-- This summary lists assigned access. Verify actual reads using both logins separately.
select u.email, p.name as project, pm.role as project_role,
       count(t.id)::int as assigned_team_count,
       string_agg(t.name, ', ' order by t.name) as assigned_teams
from public.project_memberships pm
join auth.users u on u.id = pm.user_id
join public.projects p on p.id = pm.project_id
left join public.teams t on t.project_id = pm.project_id and (
    pm.role = 'pm' or exists (
        select 1 from public.team_memberships tm
        where tm.project_id = pm.project_id and tm.team_id = t.id and tm.user_id = pm.user_id
    )
)
where u.email in ('pm@example.test', 'member@example.test')
group by u.email, p.id, p.name, pm.role
order by u.email desc;"""


if __name__ == "__main__":
    print(setup_sql())
