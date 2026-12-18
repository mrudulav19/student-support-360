-- =====================================================================
-- Student Support 360 — Milestone 1: initial schema, auth triggers, RLS
-- Target: Supabase (PostgreSQL 15+). Apply with `supabase db push`
-- or paste into the Supabase SQL editor.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Types
-- ---------------------------------------------------------------------
create type public.app_role as enum ('admin', 'teacher', 'student');
create type public.account_status as enum ('active', 'inactive', 'suspended', 'graduated');
create type public.enrollment_status as enum ('active', 'completed', 'dropped');

create sequence public.student_code_seq start 1000;
create sequence public.teacher_code_seq start 100;

-- ---------------------------------------------------------------------
-- Tables
-- ---------------------------------------------------------------------
create table public.profiles (
  id          uuid primary key references auth.users (id) on delete cascade,
  email       text not null unique,
  full_name   text not null default '' check (char_length(full_name) <= 120),
  role        public.app_role not null default 'student',
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table public.teachers (
  id             uuid primary key default gen_random_uuid(),
  profile_id     uuid not null unique references public.profiles (id) on delete cascade,
  employee_code  text not null unique default ('TCH' || nextval('public.teacher_code_seq')::text),
  department     text not null default '' check (char_length(department) <= 120),
  designation    text not null default '' check (char_length(designation) <= 120),
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);

create table public.students (
  id               uuid primary key default gen_random_uuid(),
  profile_id       uuid not null unique references public.profiles (id) on delete cascade,
  student_code     text not null unique default ('STU' || nextval('public.student_code_seq')::text),
  department       text not null default '' check (char_length(department) <= 120),
  semester         smallint check (semester between 1 and 12),
  enrollment_year  smallint check (enrollment_year between 1990 and 2100),
  account_status   public.account_status not null default 'active',
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);

create table public.courses (
  id          uuid primary key default gen_random_uuid(),
  code        text not null unique check (code ~ '^[A-Z0-9-]{2,20}$'),
  title       text not null check (char_length(title) between 2 and 200),
  department  text not null default '' check (char_length(department) <= 120),
  semester    smallint check (semester between 1 and 12),
  credits     smallint not null default 3 check (credits between 0 and 30),
  teacher_id  uuid references public.teachers (id) on delete set null,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table public.enrollments (
  id           uuid primary key default gen_random_uuid(),
  student_id   uuid not null references public.students (id) on delete cascade,
  course_id    uuid not null references public.courses (id) on delete cascade,
  status       public.enrollment_status not null default 'active',
  enrolled_at  timestamptz not null default now(),
  unique (student_id, course_id)
);

create index courses_teacher_id_idx on public.courses (teacher_id);
create index enrollments_course_id_idx on public.enrollments (course_id);
create index enrollments_student_id_idx on public.enrollments (student_id);

-- ---------------------------------------------------------------------
-- updated_at maintenance
-- ---------------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create trigger profiles_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();
create trigger teachers_updated_at before update on public.teachers
  for each row execute function public.set_updated_at();
create trigger students_updated_at before update on public.students
  for each row execute function public.set_updated_at();
create trigger courses_updated_at before update on public.courses
  for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------
-- RLS helper functions (SECURITY DEFINER avoids recursive policy checks)
-- ---------------------------------------------------------------------
create or replace function public.get_my_role()
returns public.app_role language sql stable security definer set search_path = '' as $$
  select p.role from public.profiles p where p.id = (select auth.uid());
$$;

create or replace function public.is_admin()
returns boolean language sql stable security definer set search_path = '' as $$
  select coalesce(public.get_my_role() = 'admin', false);
$$;

create or replace function public.my_teacher_id()
returns uuid language sql stable security definer set search_path = '' as $$
  select t.id from public.teachers t
  join public.profiles p on p.id = t.profile_id
  where t.profile_id = (select auth.uid()) and p.role = 'teacher';
$$;

create or replace function public.my_student_id()
returns uuid language sql stable security definer set search_path = '' as $$
  select s.id from public.students s
  join public.profiles p on p.id = s.profile_id
  where s.profile_id = (select auth.uid()) and p.role = 'student';
$$;

-- True when the current user is a teacher of a course the student is enrolled in.
create or replace function public.teaches_student(target_student_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1
    from public.enrollments e
    join public.courses c on c.id = e.course_id
    where e.student_id = target_student_id
      and c.teacher_id = public.my_teacher_id()
  );
$$;

create or replace function public.teaches_student_profile(target_profile_id uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1
    from public.students s
    where s.profile_id = target_profile_id
      and public.teaches_student(s.id)
  );
$$;

-- True while the Supabase Auth session behind the current token still exists.
-- Signing out deletes the session, so the API rejects that token immediately
-- instead of waiting for it to expire.
create or replace function public.current_session_active()
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from auth.sessions s
    where s.id = nullif((select auth.jwt()) ->> 'session_id', '')::uuid
      and s.user_id = (select auth.uid())
  );
$$;

-- ---------------------------------------------------------------------
-- Auth integration
-- ---------------------------------------------------------------------
-- Every new auth user gets a profile with the least-privileged role.
-- Roles are NEVER taken from client-supplied signup metadata.
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, email, full_name, role)
  values (
    new.id,
    new.email,
    left(coalesce(new.raw_user_meta_data ->> 'full_name', ''), 120),
    'student'
  );
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Keep the role-specific record in step with profiles.role.
-- Records for a previous role are kept (to preserve academic history) but are
-- inert: the my_student_id()/my_teacher_id() helpers also check the current role.
create or replace function public.sync_role_record()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.role = 'student' then
    insert into public.students (profile_id) values (new.id)
    on conflict (profile_id) do nothing;
  elsif new.role = 'teacher' then
    insert into public.teachers (profile_id) values (new.id)
    on conflict (profile_id) do nothing;
  end if;
  return new;
end;
$$;

create trigger profiles_sync_role_record
  after insert or update of role on public.profiles
  for each row execute function public.sync_role_record();

-- Only administrators (or trusted server roles) may change role or email.
create or replace function public.guard_profile_update()
returns trigger language plpgsql set search_path = '' as $$
begin
  if current_user in ('authenticated', 'anon') and not public.is_admin() then
    if new.role is distinct from old.role then
      raise exception 'Only administrators can change roles' using errcode = '42501';
    end if;
    if new.email is distinct from old.email then
      raise exception 'Email can only be changed through authentication' using errcode = '42501';
    end if;
  end if;
  if new.id is distinct from old.id then
    raise exception 'Profile id is immutable' using errcode = '42501';
  end if;
  return new;
end;
$$;

create trigger profiles_guard_update
  before update on public.profiles
  for each row execute function public.guard_profile_update();

-- ---------------------------------------------------------------------
-- Privileges: the anon role has no access to application tables.
-- ---------------------------------------------------------------------
revoke all on public.profiles, public.teachers, public.students,
              public.courses, public.enrollments from anon;
grant select, insert, update, delete on public.profiles, public.teachers, public.students,
              public.courses, public.enrollments to authenticated;
grant usage on sequence public.student_code_seq, public.teacher_code_seq to authenticated;
revoke execute on function public.handle_new_user() from public, anon, authenticated;
revoke execute on function public.sync_role_record() from public, anon, authenticated;

-- ---------------------------------------------------------------------
-- Row Level Security
-- ---------------------------------------------------------------------
alter table public.profiles    enable row level security;
alter table public.teachers    enable row level security;
alter table public.students    enable row level security;
alter table public.courses     enable row level security;
alter table public.enrollments enable row level security;

-- profiles
-- Teacher profiles form a staff directory visible to signed-in users.
create policy "profiles: read own, teachers, taught students, or admin"
  on public.profiles for select to authenticated
  using (
    id = (select auth.uid())
    or role = 'teacher'
    or public.is_admin()
    or public.teaches_student_profile(id)
  );
create policy "profiles: update own or admin"
  on public.profiles for update to authenticated
  using (id = (select auth.uid()) or public.is_admin())
  with check (id = (select auth.uid()) or public.is_admin());
create policy "profiles: admin delete"
  on public.profiles for delete to authenticated
  using (public.is_admin());

-- teachers (directory is visible to signed-in users)
create policy "teachers: read for signed-in users"
  on public.teachers for select to authenticated using (true);
create policy "teachers: admin insert"
  on public.teachers for insert to authenticated with check (public.is_admin());
create policy "teachers: admin or self update"
  on public.teachers for update to authenticated
  using (public.is_admin() or id = public.my_teacher_id())
  with check (public.is_admin() or id = public.my_teacher_id());
create policy "teachers: admin delete"
  on public.teachers for delete to authenticated using (public.is_admin());

-- students
create policy "students: read own, taught, or admin"
  on public.students for select to authenticated
  using (id = public.my_student_id() or public.is_admin() or public.teaches_student(id));
create policy "students: admin insert"
  on public.students for insert to authenticated with check (public.is_admin());
create policy "students: admin update"
  on public.students for update to authenticated
  using (public.is_admin()) with check (public.is_admin());
create policy "students: admin delete"
  on public.students for delete to authenticated using (public.is_admin());

-- courses (catalogue is visible to signed-in users)
create policy "courses: read for signed-in users"
  on public.courses for select to authenticated using (true);
create policy "courses: admin insert"
  on public.courses for insert to authenticated with check (public.is_admin());
create policy "courses: admin or owning teacher update"
  on public.courses for update to authenticated
  using (public.is_admin() or teacher_id = public.my_teacher_id())
  with check (public.is_admin() or teacher_id = public.my_teacher_id());
create policy "courses: admin delete"
  on public.courses for delete to authenticated using (public.is_admin());

-- enrollments
create policy "enrollments: read own, own course, or admin"
  on public.enrollments for select to authenticated
  using (
    student_id = public.my_student_id()
    or public.is_admin()
    or exists (select 1 from public.courses c
               where c.id = course_id and c.teacher_id = public.my_teacher_id())
  );
create policy "enrollments: admin insert"
  on public.enrollments for insert to authenticated with check (public.is_admin());
create policy "enrollments: admin update"
  on public.enrollments for update to authenticated
  using (public.is_admin()) with check (public.is_admin());
create policy "enrollments: admin delete"
  on public.enrollments for delete to authenticated using (public.is_admin());
