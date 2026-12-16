-- Run only in a disposable development project, after creating the two Auth users.
-- Resolving by email keeps passwords and environment-specific IDs out of source.
do $$
declare
    manager uuid;
    developer uuid;
    org uuid := '10000000-0000-4000-8000-000000000001';
    a uuid := '20000000-0000-4000-8000-000000000001';
    b uuid := '20000000-0000-4000-8000-000000000002';
    dev uuid := '30000000-0000-4000-8000-000000000001';
begin
    select id into strict manager from auth.users where email = 'pm@example.test';
    select id into strict developer from auth.users where email = 'member@example.test';

    insert into public.organisations (id, name) values (org, 'Pilot Lab')
      on conflict (id) do nothing;
    insert into public.projects (id, organisation_id, name) values
      (a, org, 'Project A'), (b, org, 'Project B')
      on conflict (id) do nothing;
    insert into public.teams (id, project_id, name) values
      (dev, a, 'Development'),
      ('30000000-0000-4000-8000-000000000002', a, 'Design'),
      ('30000000-0000-4000-8000-000000000003', a, 'Testing'),
      ('30000000-0000-4000-8000-000000000004', a, 'Social Media')
      on conflict (id) do nothing;
    insert into public.project_memberships (project_id, user_id, role) values
      (a, manager, 'pm'), (a, developer, 'member')
      on conflict (project_id, user_id) do update set role = excluded.role;
    insert into public.team_memberships (project_id, team_id, user_id)
      values (a, dev, developer) on conflict do nothing;
exception
    when no_data_found or too_many_rows then
      raise exception 'Expected exactly one Auth user each for pm@example.test and member@example.test';
end $$;
