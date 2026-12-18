# Milestone tracker

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project setup and authentication | ✅ Built and tested locally; awaiting live-Supabase check and approval |
| 2 | Student management and academic records | ⏳ Not started |
| 3 | Student academic dashboard and analytics | ⏳ Not started |
| 4 | Early warning and intervention engine | ⏳ Not started |
| 5 | Mental health counselling and wellbeing support | ⏳ Not started |
| 6 | Notifications and academic reminders | ⏳ Not started |
| 7 | Data import, reports and administration | ⏳ Not started |
| 8 | Security, testing and deployment | ⏳ Not started |

## Milestone 1: Project setup and authentication

| Task | Status | Where |
| --- | --- | --- |
| React + TypeScript + Vite frontend | ✅ | `frontend/` |
| Tailwind CSS + Lucide React | ✅ | `frontend/vite.config.ts`, `src/index.css` |
| FastAPI backend | ✅ | `backend/app/` |
| PostgreSQL through Supabase | ✅ | `backend/app/db.py` (pooler-compatible) |
| Supabase Authentication | ✅ | `frontend/src/auth/AuthProvider.tsx`, `backend/app/auth.py` (JWKS + legacy HS256) |
| Login, signup, logout | ✅ | `LoginPage.tsx`, `SignupPage.tsx`, `AppLayout.tsx`; server-side session check |
| Roles: Administrator, Teacher, Student | ✅ | `profiles.role`, `require_roles()`, `RequireRole` |
| Protected routes | ✅ | `frontend/src/auth/guards.tsx` |
| Row Level Security | ✅ | `supabase/migrations/…_initial_schema.sql` |
| Initial schema: profiles, students, teachers, courses, enrollments | ✅ | same migration |
| `.env.example`, `.gitignore`, repo structure, CI | ✅ | root, `frontend/`, `backend/`, `.github/` |

### Completion tests

| Test | Automated coverage | Live Supabase check |
| --- | --- | --- |
| User can register and log in | `test_rls.py::test_signup_creates_student_profile…`, `auth-forms.test.tsx` | `verify_milestone1.py` |
| User can log out | `test_api.py::test_token_is_rejected_after_sign_out`, `routing.test.tsx` | `verify_milestone1.py` |
| Protected pages require authentication | `routing.test.tsx`, `test_api.py::test_protected_endpoint_requires_token` | `verify_milestone1.py` |
| Each role sees the correct dashboard | `routing.test.tsx`, `test_api.py::test_each_role_gets_its_own_profile` | `verify_milestone1.py` |
| Students cannot access administrator routes | `routing.test.tsx`, `test_api.py::test_students_and_teachers_cannot_use_admin_routes` | `verify_milestone1.py` |
| Database access policies are working | `test_rls.py` (12 tests) | `verify_milestone1.py` (via Supabase REST) |

### Design decisions

- Self sign-up always creates a **student** (approved by Mrudula, 2026-12-18). Administrators promote staff in *Users & roles*. This prevents anyone from registering as an administrator.
- Changing a role keeps the old role's record (for academic history) but it becomes inert: helper functions check the current role.
- Administrators cannot change their own role (prevents lock-out).

### Known gaps / notes

- Course, enrollment and student-detail editing screens are Milestone 2 scope; Milestone 1 seeds them with `scripts/seed_demo.py`.
- Production bundle is ~515 kB (one chunk); route-level code splitting is planned for Milestone 8.
