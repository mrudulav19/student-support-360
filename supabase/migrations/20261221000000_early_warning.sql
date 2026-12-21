-- =====================================================================
-- Student Support 360 - Milestone 4: early warning and intervention engine
-- Run after 20261220000000_academic_records.sql.
--
-- The warning engine itself lives in the API (backend/app/warnings.py) so its
-- rules are readable and unit-tested. This migration stores its configuration,
-- its results, their history, and the teachers' interventions, and queues
-- students for re-evaluation whenever their academic records change - however
-- the change is made (API, Supabase dashboard or REST).
--
-- Warnings are indicators for supportive intervention, not dropout predictions.
-- Students cannot read warnings or interventions; their teachers and
-- administrators can.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Configurable thresholds (one row)
-- ---------------------------------------------------------------------
create table public.warning_settings (
  id                          boolean primary key default true check (id),
  attendance_threshold        numeric(5,2) not null default 75 check (attendance_threshold between 0 and 100),
  attendance_severe           numeric(5,2) not null default 60 check (attendance_severe between 0 and 100),
  min_attendance_sessions     int not null default 5 check (min_attendance_sessions between 1 and 100),
  recent_days                 int not null default 14 check (recent_days between 3 and 90),
  repeated_absences           int not null default 3 check (repeated_absences between 1 and 50),
  missing_assignments         int not null default 2 check (missing_assignments between 1 and 50),
  missing_assignments_severe  int not null default 4 check (missing_assignments_severe between 1 and 50),
  late_submissions            int not null default 3 check (late_submissions between 1 and 50),
  assignment_benchmark        numeric(5,2) not null default 50 check (assignment_benchmark between 0 and 100),
  exam_benchmark              numeric(5,2) not null default 50 check (exam_benchmark between 0 and 100),
  min_results                 int not null default 2 check (min_results between 1 and 20),
  decline_points              numeric(5,2) not null default 10 check (decline_points between 1 and 100),
  needs_attention_score       int not null default 2 check (needs_attention_score between 1 and 50),
  support_recommended_score   int not null default 6 check (support_recommended_score between 1 and 50),
  support_min_areas           int not null default 2 check (support_min_areas between 1 and 3),
  updated_at                  timestamptz not null default now(),
  updated_by                  uuid references public.profiles (id) on delete set null,
  check (attendance_severe <= attendance_threshold),
  check (missing_assignments_severe >= missing_assignments),
  check (support_recommended_score > needs_attention_score)
);
insert into public.warning_settings default values;

-- ---------------------------------------------------------------------
-- Current warning per student, and its history
-- ---------------------------------------------------------------------
create type public.warning_category as enum ('on_track', 'needs_attention', 'support_recommended');

create table public.student_warnings (
  student_id       uuid primary key references public.students (id) on delete cascade,
  category         public.warning_category not null,
  score            int not null,
  indicators       jsonb not null default '[]'::jsonb,   -- [{code, area, points, reason}]
  metrics          jsonb not null default '{}'::jsonb,
  evaluated_at     timestamptz not null default now(),
  changed_at       timestamptz not null default now(),   -- when the category or reasons last changed
  acknowledged_at  timestamptz,
  acknowledged_by  uuid references public.profiles (id) on delete set null
);
create index student_warnings_category_idx on public.student_warnings (category);

create table public.warning_history (
  id                 uuid primary key default gen_random_uuid(),
  student_id         uuid not null references public.students (id) on delete cascade,
  category           public.warning_category not null,
  previous_category  public.warning_category,
  score              int not null,
  indicators         jsonb not null default '[]'::jsonb,
  created_at         timestamptz not null default now(),
  acknowledged_at    timestamptz,
  acknowledged_by    uuid references public.profiles (id) on delete set null
);
create index warning_history_student_idx on public.warning_history (student_id, created_at desc);

-- Students whose records changed since their last evaluation.
create table public.warning_refresh_queue (
  student_id  uuid primary key references public.students (id) on delete cascade,
  queued_at   timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- Interventions
-- ---------------------------------------------------------------------
create type public.intervention_status as enum ('pending', 'in_progress', 'follow_up_scheduled', 'resolved');

create table public.interventions (
  id              uuid primary key default gen_random_uuid(),
  student_id      uuid not null references public.students (id) on delete cascade,
  title           text not null check (char_length(title) between 3 and 200),
  status          public.intervention_status not null default 'pending',
  follow_up_date  date,
  warning_id      uuid references public.warning_history (id) on delete set null,
  created_by      uuid references public.profiles (id) on delete set null default auth.uid(),
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  resolved_at     timestamptz,
  check (status <> 'follow_up_scheduled' or follow_up_date is not null)
);
create index interventions_student_idx on public.interventions (student_id, created_at desc);
create index interventions_status_idx on public.interventions (status);

create table public.intervention_notes (
  id               uuid primary key default gen_random_uuid(),
  intervention_id  uuid not null references public.interventions (id) on delete cascade,
  body             text not null check (char_length(body) between 1 and 4000),
  status_change    public.intervention_status,
  created_by       uuid references public.profiles (id) on delete set null default auth.uid(),
  created_at       timestamptz not null default now()
);
create index intervention_notes_idx on public.intervention_notes (intervention_id, created_at);

create or replace function public.touch_intervention()
returns trigger language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  if new.status = 'resolved' and (tg_op = 'INSERT' or old.status <> 'resolved') then
    new.resolved_at := now();
  elsif new.status <> 'resolved' then
    new.resolved_at := null;
  end if;
  if tg_op = 'UPDATE' then
    new.created_by := old.created_by;
    new.student_id := old.student_id;
    new.created_at := old.created_at;
  end if;
  return new;
end;
$$;
create trigger interventions_touch before insert or update on public.interventions
  for each row execute function public.touch_intervention();
revoke execute on function public.touch_intervention() from public, anon, authenticated;

-- ---------------------------------------------------------------------
-- Queue students for re-evaluation when their records change
-- ---------------------------------------------------------------------
create or replace function public.queue_warning_refresh()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  row_data record;
begin
  row_data := case when tg_op = 'DELETE' then old else new end;
  -- The exists() checks skip students that are being deleted (cascades).
  if tg_table_name in ('assignment_submissions', 'attendance_records', 'exam_results', 'enrollments') then
    insert into public.warning_refresh_queue (student_id)
    select s.id from public.students s where s.id = row_data.student_id
    on conflict (student_id) do update set queued_at = now();
  elsif tg_table_name in ('assignments', 'exams') then
    insert into public.warning_refresh_queue (student_id)
    select e.student_id from public.enrollments e
    join public.students s on s.id = e.student_id
    where e.course_id = row_data.course_id
    on conflict (student_id) do update set queued_at = now();
  elsif tg_table_name = 'students' then
    insert into public.warning_refresh_queue (student_id) values (row_data.id)
    on conflict (student_id) do update set queued_at = now();
  end if;
  return null;
end;
$$;
revoke execute on function public.queue_warning_refresh() from public, anon, authenticated;

create trigger queue_warning_refresh after insert or update or delete on public.assignment_submissions
  for each row execute function public.queue_warning_refresh();
create trigger queue_warning_refresh after insert or update or delete on public.attendance_records
  for each row execute function public.queue_warning_refresh();
create trigger queue_warning_refresh after insert or update or delete on public.exam_results
  for each row execute function public.queue_warning_refresh();
create trigger queue_warning_refresh after insert or update or delete on public.enrollments
  for each row execute function public.queue_warning_refresh();
create trigger queue_warning_refresh after insert or update or delete on public.assignments
  for each row execute function public.queue_warning_refresh();
create trigger queue_warning_refresh after insert or update or delete on public.exams
  for each row execute function public.queue_warning_refresh();
create trigger queue_warning_refresh after update of account_status, profile_id on public.students
  for each row execute function public.queue_warning_refresh();

-- Acknowledging a warning: only a teacher of the student or an administrator,
-- and only the acknowledgement columns change.
create or replace function public.acknowledge_warning(target_student_id uuid)
returns timestamptz language plpgsql security definer set search_path = '' as $$
declare
  stamp timestamptz := now();
begin
  if not (public.is_admin() or public.teaches_student(target_student_id)) then
    raise exception 'Only the student''s teachers or an administrator can acknowledge this warning'
      using errcode = '42501';
  end if;
  update public.student_warnings
     set acknowledged_at = stamp, acknowledged_by = (select auth.uid())
   where student_id = target_student_id;
  if not found then
    raise exception 'No warning has been evaluated for this student yet' using errcode = 'P0002';
  end if;
  update public.warning_history
     set acknowledged_at = stamp, acknowledged_by = (select auth.uid())
   where id = (select h.id from public.warning_history h where h.student_id = target_student_id
               order by h.created_at desc limit 1);
  return stamp;
end;
$$;
revoke execute on function public.acknowledge_warning(uuid) from public, anon;
grant execute on function public.acknowledge_warning(uuid) to authenticated;

-- Can the signed-in user see this student's warnings and interventions?
create or replace function public.can_support_student(target_student_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select public.is_admin() or public.teaches_student(target_student_id);
$$;

-- ---------------------------------------------------------------------
-- Privileges and Row Level Security
-- ---------------------------------------------------------------------
revoke all on public.warning_settings, public.student_warnings, public.warning_history,
              public.warning_refresh_queue, public.interventions, public.intervention_notes from anon;
-- Supabase grants everything on new tables by default; take it back and grant only what is needed.
revoke all on public.warning_settings, public.student_warnings, public.warning_history,
              public.warning_refresh_queue, public.interventions, public.intervention_notes from authenticated;
grant select, update on public.warning_settings to authenticated;
grant select on public.student_warnings, public.warning_history to authenticated;
grant select, insert, update, delete on public.interventions to authenticated;
grant select, insert on public.intervention_notes to authenticated;

alter table public.warning_settings      enable row level security;
alter table public.student_warnings      enable row level security;
alter table public.warning_history       enable row level security;
alter table public.warning_refresh_queue enable row level security;
alter table public.interventions         enable row level security;
alter table public.intervention_notes    enable row level security;

create policy "warning settings: staff read"
  on public.warning_settings for select to authenticated
  using (public.is_admin() or public.my_teacher_id() is not null);
create policy "warning settings: administrators update"
  on public.warning_settings for update to authenticated
  using (public.is_admin()) with check (public.is_admin());

create policy "student warnings: staff of the student read"
  on public.student_warnings for select to authenticated using (public.can_support_student(student_id));
create policy "warning history: staff of the student read"
  on public.warning_history for select to authenticated using (public.can_support_student(student_id));

create policy "interventions: staff of the student read"
  on public.interventions for select to authenticated using (public.can_support_student(student_id));
create policy "interventions: staff of the student create"
  on public.interventions for insert to authenticated
  with check (public.can_support_student(student_id) and created_by = (select auth.uid()));
create policy "interventions: staff of the student update"
  on public.interventions for update to authenticated
  using (public.can_support_student(student_id)) with check (public.can_support_student(student_id));
create policy "interventions: creator or administrator deletes"
  on public.interventions for delete to authenticated
  using (public.is_admin() or created_by = (select auth.uid()));

create policy "intervention notes: read with the intervention"
  on public.intervention_notes for select to authenticated
  using (exists (select 1 from public.interventions i
                 where i.id = intervention_id and public.can_support_student(i.student_id)));
create policy "intervention notes: add to a visible intervention"
  on public.intervention_notes for insert to authenticated
  with check (created_by = (select auth.uid()) and exists (
    select 1 from public.interventions i where i.id = intervention_id and public.can_support_student(i.student_id)));

-- Everyone already in the system gets evaluated on the first request after this migration.
insert into public.warning_refresh_queue (student_id) select id from public.students on conflict do nothing;
