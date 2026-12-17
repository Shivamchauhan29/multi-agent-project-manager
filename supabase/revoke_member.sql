-- Development fixture only. The foreign key also removes the Development assignment.
delete from public.project_memberships pm
using auth.users u
where pm.user_id = u.id and u.email = 'member@example.test'
  and pm.project_id = '20000000-0000-4000-8000-000000000001'
  and pm.role = 'member'
  and (select array_agg(tm.team_id) from public.team_memberships tm
       where tm.user_id = pm.user_id and tm.project_id = pm.project_id)
      = array['30000000-0000-4000-8000-000000000001'::uuid]
returning 'REVOKED' as result;
