-- Restore only the development member and Development assignment.
do $$
declare
    developer uuid;
    a uuid := '20000000-0000-4000-8000-000000000001';
begin
    select id into strict developer from auth.users where email = 'member@example.test';
    insert into public.project_memberships(project_id, user_id, role)
        values (a, developer, 'member') on conflict do nothing;
    insert into public.team_memberships(project_id, team_id, user_id)
        values (a, '30000000-0000-4000-8000-000000000001', developer) on conflict do nothing;
end $$;
