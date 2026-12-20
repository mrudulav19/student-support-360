-- =====================================================================
-- Student Support 360 — Milestone 2: student records and academic data
-- Adds: student record fields, academic terms (semesters), assignments,
-- submissions, attendance, examinations and results, with RLS.
-- Apply after 20261218000000_initial_schema.sql.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Student records no longer require a login account.
-- Administrators can create a student record before the student signs up;
-- the record is linked to the account when the student confirms the same email.
-- ---------------------------------------------------------------------
alter table public.students
  add column full_name text not null default '' check (char_length(full_name) <= 120),
  add column email text,
  add column program text not null default '' check (char_length(program) <= 160),
  alter column profile_id drop not null;

update public.students s
set full_name = p.full_name, email = p.email
from public.profiles p
where p.id = s.profile_id;

-- Records left over from a previous role (e.g. a teacher who first signed up
-- as a student) keep their link but no email, so they never block a real record.
update public.students s
set email = null
from public.profiles p
where p.id = s.profile_id and p.role <> 'student';

alter table public.students
  add constraint students_email_format check (email is null or email ~* '^[^\s@]+@[^\s@]+\.[^\s@]+$');
create unique index students_email_key on public.students (lower(email));
alter table public.students
  add constraint students_code_format check (student_code ~ '^[A-Za-z0-9-]{2,30}$');

-- ---------------------------------------------------------------------
-- Academic terms ("semesters" on the calendar, e.g. "Odd Semester 2026-27").
-- students.semester / courses.semester remain the level (1-12).
-- ---------------------------------------------------------------------
create type public.term_status as enum ('upcoming', 'active', 'completed');

create table public.academic_terms (
  id          uuid primary key default gen_random_uuid(),
  name        text not null unique check (char_length(name) between 2 and 80),
  start_date  date not null,
  end_date    date not null,
  status      public.term_status not null default 'upcoming',
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  check (end_date > start_date)
);

alter table public.courses add column term_id uuid references public.academic_terms (id) on delete set null;
create index courses_term_id_idx on public.courses (term_id);

-- ---------------------------------------------------------------------
-- Assignments and submissions
-- ---------------------------------------------------------------------
create type public.submission_status as enum ('not_submitted', 'submitted', 'late', 'graded');

create table public.assignments (
  id           uuid primary key default gen_random_uuid(),
  course_id    uuid not null references public.courses (id) on delete cascade,
  title        text not null check (char_length(title) between 2 and 200),
  description  text not null default '' check (char_length(description) <= 4000),
  max_marks    numeric(6,2) not null check (max_marks > 0 and max_marks <= 1000),
  due_at       timestamptz not null,
  created_by   uuid references public.profiles (id) on delete set null default auth.uid(),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create index assignments_course_id_idx on public.assignments (course_id, due_at);

create table public.assignment_submissions (
  id                uuid primary key default gen_random_uuid(),
  assignment_id     uuid not null references public.assignments (id) on delete cascade,
  student_id        uuid not null references public.students (id) on delete cascade,
  status            public.submission_status not null default 'not_submitted',
  submitted_at      timestamptz,
  is_late           boolean not null default false,
  marks_obtained    numeric(6,2) check (marks_obtained >= 0),
  teacher_comments  text not null default '' check (char_length(teacher_comments) <= 2000),
  recorded_by       uuid references public.profiles (id) on delete set null default auth.uid(),
  updated_at        timestamptz not null default now(),
  unique (assignment_id, student_id)
);
create index assignment_submissions_student_idx on public.assignment_submissions (student_id);

-- ---------------------------------------------------------------------
-- Attendance
-- ---------------------------------------------------------------------
create type public.attendance_status as enum ('present', 'absent', 'leave');

create table public.attendance_records (
  id           uuid primary key default gen_random_uuid(),
  course_id    uuid not null references public.courses (id) on delete cascade,
  student_id   uuid not null references public.students (id) on delete cascade,
  date         date not null,
  status       public.attendance_status not null,
  remarks      text not null default '' check (char_length(remarks) <= 500),
  recorded_by  uuid references public.profiles (id) on delete set null default auth.uid(),
  updated_at   timestamptz not null default now(),
  unique (course_id, student_id, date)
);
create index attendance_student_idx on public.attendance_records (student_id, date);
create index attendance_course_date_idx on public.attendance_records (course_id, date);

-- ---------------------------------------------------------------------
-- Examinations and results
-- ---------------------------------------------------------------------
create table public.exams (
  id          uuid primary key default gen_random_uuid(),
  course_id   uuid not null references public.courses (id) on delete cascade,
  name        text not null check (char_length(name) between 2 and 120),
  max_marks   numeric(6,2) not null check (max_marks > 0 and max_marks <= 1000),
  exam_date   date not null,
  created_by  uuid references public.profiles (id) on delete set null default auth.uid(),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index exams_course_id_idx on public.exams (course_id, exam_date);

create table public.exam_results (
  id              uuid primary key default gen_random_uuid(),
  exam_id         uuid not null references public.exams (id) on delete cascade,
  student_id      uuid not null references public.students (id) on delete cascade,
  marks_obtained  numeric(6,2) not null check (marks_obtained >= 0),
  remarks         text not null default '' check (char_length(remarks) <= 1000),
  recorded_by     uuid references public.profiles (id) on delete set null default auth.uid(),
  updated_at      timestamptz not null default now(),
  unique (exam_id, student_id)
);
create index exam_results_student_idx on public.exam_results (student_id);

-- ---------------------------------------------------------------------
-- updated_at triggers
-- ---------------------------------------------------------------------
create trigger academic_terms_updated_at before update on public.academic_terms
  for each row execute function public.set_updated_at();
create trigger assignments_updated_at before update on public.assignments
  for each row execute function public.set_updated_at();
create trigger assignment_submissions_updated_at before update on public.assignment_submissions
  for each row execute function public.set_updated_at();
create trigger attendance_records_updated_at before update on public.attendance_records
  for each row execute function public.set_updated_at();
create trigger exams_updated_at before update on public.exams
  for each row execute function public.set_updated_at();
create trigger exam_results_updated_at before update on public.exam_results
  for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------
-- Helpers
-- ---------------------------------------------------------------------
create or replace function public.is_enrolled(target_student_id uuid, target_course_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.enrollments e
    where e.student_id = target_student_id and e.course_id = target_course_id
  );
$$;

-- Admin, or the teacher assigned to the course.
create or replace function public.can_manage_course(target_course_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select public.is_admin() or exists (
    select 1 from public.courses c
    where c.id = target_course_id and c.teacher_id = public.my_teacher_id()
  );
$$;

-- Anyone who may read the course's academic content: managers and enrolled students.
create or replace function public.can_view_course(target_course_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select public.can_manage_course(target_course_id)
      or public.is_enrolled(public.my_student_id(), target_course_id);
$$;

-- A student record is active unless it belongs to an account that now has a staff role.
create or replace function public.student_record_active(target_profile_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select target_profile_id is null or exists (
    select 1 from public.profiles p where p.id = target_profile_id and p.role = 'student'
  );
$$;

-- ---------------------------------------------------------------------
-- Data integrity: academic records only for enrolled students, marks within range.
-- ---------------------------------------------------------------------
create or replace function public.validate_submission()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  a record;
begin
  select course_id, max_marks, due_at into a from public.assignments where id = new.assignment_id;
  if not public.is_enrolled(new.student_id, a.course_id) then
    raise exception 'Student is not enrolled in this course' using errcode = '23514';
  end if;
  if new.marks_obtained is not null and new.marks_obtained > a.max_marks then
    raise exception 'Marks obtained cannot exceed maximum marks (%)', a.max_marks using errcode = '23514';
  end if;
  if new.status = 'not_submitted' then
    new.submitted_at := null;
    new.marks_obtained := null;
  else
    new.submitted_at := coalesce(new.submitted_at, now());
  end if;
  if new.status = 'graded' and new.marks_obtained is null then
    raise exception 'Enter marks obtained to mark a submission as graded' using errcode = '23514';
  end if;
  new.is_late := new.submitted_at is not null and new.submitted_at > a.due_at;
  -- A submission recorded after the deadline is a late submission until it is graded.
  if new.status = 'submitted' and new.is_late then
    new.status := 'late';
  elsif new.status = 'late' and not new.is_late then
    new.status := 'submitted';
  end if;
  return new;
end;
$$;

create trigger assignment_submissions_validate
  before insert or update on public.assignment_submissions
  for each row execute function public.validate_submission();

create or replace function public.validate_attendance()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_enrolled(new.student_id, new.course_id) then
    raise exception 'Student is not enrolled in this course' using errcode = '23514';
  end if;
  if new.date > current_date then
    raise exception 'Attendance cannot be recorded for a future date' using errcode = '23514';
  end if;
  return new;
end;
$$;

create trigger attendance_records_validate
  before insert or update on public.attendance_records
  for each row execute function public.validate_attendance();

create or replace function public.validate_exam_result()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  e record;
begin
  select course_id, max_marks into e from public.exams where id = new.exam_id;
  if not public.is_enrolled(new.student_id, e.course_id) then
    raise exception 'Student is not enrolled in this course' using errcode = '23514';
  end if;
  if new.marks_obtained > e.max_marks then
    raise exception 'Marks obtained cannot exceed maximum marks (%)', e.max_marks using errcode = '23514';
  end if;
  return new;
end;
$$;

create trigger exam_results_validate
  before insert or update on public.exam_results
  for each row execute function public.validate_exam_result();

-- Lowering max marks below a recorded score would make percentages exceed 100%.
create or replace function public.guard_max_marks()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.max_marks < old.max_marks then
    if tg_table_name = 'assignments' and exists (
      select 1 from public.assignment_submissions s
      where s.assignment_id = new.id and s.marks_obtained > new.max_marks
    ) or tg_table_name = 'exams' and exists (
      select 1 from public.exam_results r
      where r.exam_id = new.id and r.marks_obtained > new.max_marks
    ) then
      raise exception 'Some recorded marks are higher than the new maximum' using errcode = '23514';
    end if;
  end if;
  return new;
end;
$$;

create trigger assignments_guard_max_marks before update of max_marks on public.assignments
  for each row execute function public.guard_max_marks();
create trigger exams_guard_max_marks before update of max_marks on public.exams
  for each row execute function public.guard_max_marks();

-- Course content stays inside its course.
create or replace function public.guard_course_move()
returns trigger language plpgsql set search_path = '' as $$
begin
  if new.course_id is distinct from old.course_id then
    raise exception 'Records cannot be moved to another course' using errcode = '42501';
  end if;
  return new;
end;
$$;

create trigger assignments_guard_course before update of course_id on public.assignments
  for each row execute function public.guard_course_move();
create trigger exams_guard_course before update of course_id on public.exams
  for each row execute function public.guard_course_move();
create trigger attendance_guard_course before update of course_id on public.attendance_records
  for each row execute function public.guard_course_move();

-- ---------------------------------------------------------------------
-- Linking student records to login accounts
-- ---------------------------------------------------------------------
-- Replaces the Milestone 1 version: link an existing record by confirmed email,
-- otherwise create a new one.
create or replace function public.sync_role_record()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  confirmed boolean;
begin
  if new.role = 'student' then
    if exists (select 1 from public.students where profile_id = new.id) then
      return new;
    end if;
    select u.email_confirmed_at is not null into confirmed from auth.users u where u.id = new.id;
    -- Only a confirmed email may claim a record an administrator created.
    if coalesce(confirmed, false) then
      update public.students
      set profile_id = new.id
      where lower(email) = lower(new.email) and profile_id is null;
      if found then
        return new;
      end if;
    end if;
    if not exists (select 1 from public.students where lower(email) = lower(new.email)) then
      insert into public.students (profile_id, full_name, email)
      values (new.id, new.full_name, new.email);
    end if;
  elsif new.role = 'teacher' then
    insert into public.teachers (profile_id) values (new.id)
    on conflict (profile_id) do nothing;
  end if;
  return new;
end;
$$;

-- When a student confirms their email after signing up, link the waiting record.
create or replace function public.handle_email_confirmed()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.email_confirmed_at is not null and old.email_confirmed_at is null then
    update public.profiles set role = role where id = new.id and role = 'student';
  end if;
  return new;
end;
$$;

create trigger on_auth_user_email_confirmed
  after update of email_confirmed_at on auth.users
  for each row execute function public.handle_email_confirmed();

revoke execute on function public.handle_email_confirmed() from public, anon, authenticated;
revoke execute on function public.validate_submission() from public, anon, authenticated;
revoke execute on function public.validate_attendance() from public, anon, authenticated;
revoke execute on function public.validate_exam_result() from public, anon, authenticated;
revoke execute on function public.guard_max_marks() from public, anon, authenticated;

-- Keep the student record's name in step when a linked student edits their name.
create or replace function public.sync_student_name()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.full_name is distinct from old.full_name and new.role = 'student' then
    update public.students set full_name = new.full_name where profile_id = new.id;
  end if;
  return new;
end;
$$;

create trigger profiles_sync_student_name
  after update of full_name on public.profiles
  for each row execute function public.sync_student_name();
revoke execute on function public.sync_student_name() from public, anon, authenticated;

-- ---------------------------------------------------------------------
-- Privileges and Row Level Security
-- ---------------------------------------------------------------------
revoke all on public.academic_terms, public.assignments, public.assignment_submissions,
              public.attendance_records, public.exams, public.exam_results from anon;
grant select, insert, update, delete on public.academic_terms, public.assignments,
      public.assignment_submissions, public.attendance_records, public.exams,
      public.exam_results to authenticated;

alter table public.academic_terms         enable row level security;
alter table public.assignments            enable row level security;
alter table public.assignment_submissions enable row level security;
alter table public.attendance_records     enable row level security;
alter table public.exams                  enable row level security;
alter table public.exam_results           enable row level security;

-- academic terms: everyone signed in reads, administrators manage
create policy "terms: read for signed-in users"
  on public.academic_terms for select to authenticated using (true);
create policy "terms: admin insert"
  on public.academic_terms for insert to authenticated with check (public.is_admin());
create policy "terms: admin update"
  on public.academic_terms for update to authenticated using (public.is_admin()) with check (public.is_admin());
create policy "terms: admin delete"
  on public.academic_terms for delete to authenticated using (public.is_admin());

-- assignments and exams: course managers write; managers and enrolled students read
create policy "assignments: read if course visible"
  on public.assignments for select to authenticated using (public.can_view_course(course_id));
create policy "assignments: course managers insert"
  on public.assignments for insert to authenticated with check (public.can_manage_course(course_id));
create policy "assignments: course managers update"
  on public.assignments for update to authenticated
  using (public.can_manage_course(course_id)) with check (public.can_manage_course(course_id));
create policy "assignments: course managers delete"
  on public.assignments for delete to authenticated using (public.can_manage_course(course_id));

create policy "exams: read if course visible"
  on public.exams for select to authenticated using (public.can_view_course(course_id));
create policy "exams: course managers insert"
  on public.exams for insert to authenticated with check (public.can_manage_course(course_id));
create policy "exams: course managers update"
  on public.exams for update to authenticated
  using (public.can_manage_course(course_id)) with check (public.can_manage_course(course_id));
create policy "exams: course managers delete"
  on public.exams for delete to authenticated using (public.can_manage_course(course_id));

-- per-student records: the student reads their own; course managers read and write
create or replace function public.assignment_course(target_assignment_id uuid)
returns uuid language sql stable security definer set search_path = '' as $$
  select course_id from public.assignments where id = target_assignment_id;
$$;

create or replace function public.exam_course(target_exam_id uuid)
returns uuid language sql stable security definer set search_path = '' as $$
  select course_id from public.exams where id = target_exam_id;
$$;

create policy "submissions: own or course manager read"
  on public.assignment_submissions for select to authenticated
  using (student_id = public.my_student_id() or public.can_manage_course(public.assignment_course(assignment_id)));
create policy "submissions: course manager insert"
  on public.assignment_submissions for insert to authenticated
  with check (public.can_manage_course(public.assignment_course(assignment_id)));
create policy "submissions: course manager update"
  on public.assignment_submissions for update to authenticated
  using (public.can_manage_course(public.assignment_course(assignment_id)))
  with check (public.can_manage_course(public.assignment_course(assignment_id)));
create policy "submissions: course manager delete"
  on public.assignment_submissions for delete to authenticated
  using (public.can_manage_course(public.assignment_course(assignment_id)));

create policy "attendance: own or course manager read"
  on public.attendance_records for select to authenticated
  using (student_id = public.my_student_id() or public.can_manage_course(course_id));
create policy "attendance: course manager insert"
  on public.attendance_records for insert to authenticated with check (public.can_manage_course(course_id));
create policy "attendance: course manager update"
  on public.attendance_records for update to authenticated
  using (public.can_manage_course(course_id)) with check (public.can_manage_course(course_id));
create policy "attendance: course manager delete"
  on public.attendance_records for delete to authenticated using (public.can_manage_course(course_id));

create policy "exam results: own or course manager read"
  on public.exam_results for select to authenticated
  using (student_id = public.my_student_id() or public.can_manage_course(public.exam_course(exam_id)));
create policy "exam results: course manager insert"
  on public.exam_results for insert to authenticated
  with check (public.can_manage_course(public.exam_course(exam_id)));
create policy "exam results: course manager update"
  on public.exam_results for update to authenticated
  using (public.can_manage_course(public.exam_course(exam_id)))
  with check (public.can_manage_course(public.exam_course(exam_id)));
create policy "exam results: course manager delete"
  on public.exam_results for delete to authenticated
  using (public.can_manage_course(public.exam_course(exam_id)));
