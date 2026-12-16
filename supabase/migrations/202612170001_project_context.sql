-- Project access is read-only to app clients in Phase 1.
create schema if not exists extensions;
create extension if not exists vector with schema extensions;

create table public.organisations (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> '')
);

create table public.projects (
    id uuid primary key default gen_random_uuid(),
    organisation_id uuid not null references public.organisations(id) on delete cascade,
    name text not null check (btrim(name) <> '')
);

create table public.teams (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references public.projects(id) on delete cascade,
    name text not null check (btrim(name) <> ''),
    unique (project_id, id),
    unique (project_id, name)
);

create table public.project_memberships (
    project_id uuid not null references public.projects(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    role text not null check (role in ('pm', 'member')),
    primary key (project_id, user_id)
);

create table public.team_memberships (
    project_id uuid not null,
    team_id uuid not null,
    user_id uuid not null,
    primary key (project_id, team_id, user_id),
    foreign key (project_id, user_id)
      references public.project_memberships(project_id, user_id) on delete cascade,
    foreign key (project_id, team_id)
      references public.teams(project_id, id) on delete cascade
);

create index projects_by_org on public.projects(organisation_id);
create index memberships_by_user on public.project_memberships(user_id, project_id);
create index team_memberships_by_user on public.team_memberships(user_id, project_id);

alter table public.organisations enable row level security;
alter table public.projects enable row level security;
alter table public.teams enable row level security;
alter table public.project_memberships enable row level security;
alter table public.team_memberships enable row level security;

revoke all on public.organisations, public.projects, public.teams,
  public.project_memberships, public.team_memberships from public, anon, authenticated;
grant select on public.organisations, public.projects, public.teams,
  public.project_memberships, public.team_memberships to authenticated;

create policy own_project_membership on public.project_memberships
  for select to authenticated using (user_id = (select auth.uid()));

create policy own_team_membership on public.team_memberships
  for select to authenticated using (user_id = (select auth.uid()));

create policy enrolled_projects on public.projects
  for select to authenticated using (exists (
    select 1 from public.project_memberships pm
    where pm.project_id = projects.id and pm.user_id = (select auth.uid())
  ));

create policy enrolled_organisations on public.organisations
  for select to authenticated using (exists (
    select 1 from public.projects p where p.organisation_id = organisations.id
  ));

create policy visible_teams on public.teams
  for select to authenticated using (exists (
    select 1 from public.project_memberships pm
    where pm.project_id = teams.project_id and pm.user_id = (select auth.uid())
      and (pm.role = 'pm' or exists (
        select 1 from public.team_memberships tm
        where tm.user_id = pm.user_id and tm.team_id = teams.id
          and tm.project_id = teams.project_id
      ))
  ));
