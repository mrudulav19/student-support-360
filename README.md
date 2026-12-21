# Student Support 360

A full-stack academic performance and early intervention platform for students, teachers and administrators.

> **Status:** Milestone 4 of 8 (early warning and intervention engine). See [docs/MILESTONES.md](docs/MILESTONES.md).
> All data in this repository is synthetic. Never commit real student records, credentials or secrets.

## Screenshots

All data shown is synthetic.

| Student dashboard | Teacher dashboard | Administrator analytics |
| --- | --- | --- |
| ![Student dashboard](docs/screenshots/student-dashboard.png) | ![Teacher dashboard](docs/screenshots/teacher-dashboard.png) | ![Administrator analytics](docs/screenshots/admin-analytics.png) |

| Early warnings | A student's warning, history and interventions |
| --- | --- |
| ![Early warnings](docs/screenshots/early-warnings.png) | ![Student warning](docs/screenshots/student-warning.png) |

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, Lucide React, React Router |
| Backend | Python 3.12+, FastAPI, psycopg 3 |
| Database & Auth | Supabase (PostgreSQL, Supabase Auth, Row Level Security) |
| Tests | pytest (API + RLS on real PostgreSQL), Vitest + Testing Library |

## How it fits together

```
Browser (React) ──sign up / sign in──▶ Supabase Auth
      │  access token (JWT)
      ▼
FastAPI ──verifies JWT (JWKS)──▶ runs every query as the `authenticated`
      │                          role with the user's claims, so RLS applies
      ▼
Supabase PostgreSQL (students, courses, semesters, assignments, attendance, exams + RLS)
```

- **Roles** (`admin`, `teacher`, `student`) live in `public.profiles.role`. Every sign-up becomes a **student**. Roles are never read from sign-up metadata; only an administrator can change them.
- **Defence in depth:** the React router guards pages, FastAPI checks the role on every endpoint, and PostgreSQL RLS restricts every row. The API never uses the service key for user requests.
- **Sign-out is enforced server-side:** the API rejects tokens whose Supabase session has ended.

## Project structure

```
student-support-360/
├── frontend/                 React + Vite app
│   └── src/
│       ├── auth/             AuthProvider, route guards, role → home mapping
│       ├── components/       Layout and UI building blocks
│       ├── lib/              Supabase client, API client, validation
│       ├── pages/            Login, signup, profile, admin / teacher / student pages
│       └── test/             Vitest tests
├── backend/                  FastAPI app
│   ├── app/                  config, auth, db, routers
│   ├── scripts/              seed_demo.py, verify_milestone1-4.py
│   └── tests/                API, RLS and token tests
├── supabase/
│   ├── migrations/           SQL schema, triggers and RLS policies
│   └── tests/                Supabase stub used only by local tests
├── docs/MILESTONES.md        Milestone tracker
├── docs/EARLY_WARNING.md     Early warning methodology
└── .github/workflows/ci.yml  CI: backend tests on Postgres 16, frontend lint/test/build
```

## Setup

**New to Supabase?** Follow the beginner guide: [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md). The short version is below.

### 1. Supabase project (free tier)

1. Create a project at [supabase.com](https://supabase.com).
2. **SQL Editor** → paste and run each file in `supabase/migrations/`, oldest first.
3. **Authentication → Sign In / Providers → Email:** enabled. For local development you may turn off *Confirm email*; with it on, new users must click the emailed link before signing in.
4. **Authentication → URL Configuration:** Site URL `http://localhost:5173`.
5. Collect from **Project Settings → API Keys** / **Connect**: project URL, publishable key, secret key (scripts only) and the *Session pooler* connection string.

### 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then fill in the values
uvicorn app.main:get_app --factory --reload --port 8000
```

API docs: http://localhost:8000/api/docs

### 3. Synthetic demo data (optional, recommended)

```bash
cd backend && source .venv/bin/activate
python -m scripts.seed_demo
```

Creates one administrator, two teachers, six students, a semester, four courses, enrollments and four weeks of assignments, attendance and exam results, all at `@example.com`, with the password set in `DEMO_PASSWORD`. Safe to re-run.

**First administrator without the seed script:** sign up in the app, then run in the SQL Editor:

```sql
update public.profiles set role = 'admin' where email = 'you@your-domain';
```

### 4. Frontend

```bash
cd frontend
npm install
cp .env.example .env                 # then fill in the values
npm run dev
```

Open http://localhost:5173.

## Testing

```bash
# Backend + database security tests (needs a local PostgreSQL 15+ superuser connection)
cd backend && source .venv/bin/activate
TEST_DATABASE_ADMIN_URL=postgresql://postgres@127.0.0.1:5432/postgres python -m pytest

# Frontend
cd frontend
npm run lint && npm test && npm run build

# Completion tests against your live Supabase project (API must be running, seed first)
cd backend && python -m scripts.verify_milestone1 && python -m scripts.verify_milestone2 && python -m scripts.verify_milestone3 && python -m scripts.verify_milestone4
```

The backend tests create a throwaway `ss360_test` database, load a small stub of Supabase's `auth` schema and roles (`supabase/tests/supabase_stub.sql`), apply the real migrations and test RLS as the `anon` and `authenticated` roles.

## API

Interactive docs: `http://localhost:8000/api/docs`. Rules behind the numbers: [docs/ACADEMIC_RULES.md](docs/ACADEMIC_RULES.md).

| Method | Path | Access |
| --- | --- | --- |
| GET | `/api/health` | Public |
| GET / PATCH | `/api/me` | Signed in (PATCH: own name) |
| GET | `/api/admin/stats`, `/api/admin/users` · PATCH `/api/admin/users/{id}/role` | Administrator |
| GET | `/api/students` | Administrator (all), teacher (own students) |
| POST · PATCH | `/api/students`, `/api/students/{id}` | Administrator |
| GET | `/api/students/{id}` and `/assignments`, `/attendance`, `/exams` | Administrator, the student's teachers, the student |
| GET · POST · PUT · DELETE | `/api/terms` | Read: signed in. Write: administrator |
| GET · POST · PATCH · DELETE | `/api/courses`, `/api/courses/{id}` | Read: scoped by role. Write: administrator |
| GET · POST · DELETE | `/api/courses/{id}/students`, `/api/courses/{id}/enrollments` | Course teacher (read), administrator |
| GET | `/api/analytics/me` (`?term_id=&course_id=`) | Student (own dashboard) |
| GET | `/api/analytics/students/{id}` | Administrator, the student's teachers |
| GET | `/api/analytics/teaching` | Teacher (own courses), administrator (all courses) |
| GET | `/api/warnings/me` | Student (own gentle check-in: no label, score or notes) |
| GET | `/api/warnings` (`?category=&course_id=`), `/api/warnings/students/{id}` | Administrator, the student's teachers |
| POST | `/api/warnings/students/{id}/acknowledge` | Administrator, the student's teachers |
| GET · PUT | `/api/warnings/settings` | Read: staff. Write: administrator |
| GET · POST · PATCH | `/api/interventions` (`?status=`), `/api/students/{id}/interventions`, `/api/interventions/{id}`, `/api/interventions/{id}/notes` | Administrator, the student's teachers |
| GET · POST | `/api/courses/{id}/assignments` | Read: course members. Write: course teacher, administrator |
| GET · PATCH · DELETE | `/api/assignments/{id}` · PUT `/api/assignments/{id}/submissions/{student}` | Course teacher, administrator |
| GET · PUT · DELETE | `/api/courses/{id}/attendance` · GET `/attendance/summary` | Course teacher, administrator |
| GET · POST | `/api/courses/{id}/exams` | Read: course members. Write: course teacher, administrator |
| GET · PATCH · DELETE | `/api/exams/{id}` · PUT/DELETE `/api/exams/{id}/results/{student}` | Course teacher, administrator |
| GET | `/api/teacher/courses`, `/api/student/courses` | Teacher, student |

## Privacy and security

- Synthetic data only; demo accounts use the reserved `example.com` domain.
- Early warnings are indicators for supportive conversations, not dropout predictions; students see only a gentle check-in of their own, never labels, scores or intervention notes. See [docs/EARLY_WARNING.md](docs/EARLY_WARNING.md).
- `.env` files are git-ignored; only `.env.example` templates are committed.
- Frontend receives only the publishable key. The secret key is used only by the local seed and verification scripts.
