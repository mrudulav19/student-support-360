# Milestone tracker

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project setup and authentication | ✅ Complete (live check 17/17 on 2026-12-20) |
| 2 | Student management and academic records | ✅ Built and tested locally; awaiting live check and approval |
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

- Production bundle is ~550 kB (one chunk); route-level code splitting is planned for Milestone 8.

## Milestone 2: Student management and academic records

Rules and formulas: [ACADEMIC_RULES.md](ACADEMIC_RULES.md). Migration: `supabase/migrations/20261220000000_academic_records.sql`.

| Task | Status | Where |
| --- | --- | --- |
| Student directory (search; filter by department, semester, status) | ✅ | `pages/students/StudentDirectoryPage.tsx`, `GET /api/students` |
| Add, edit and view student profiles (all 8 fields) | ✅ | `StudentFormModal.tsx`, `StudentProfilePage.tsx`, `/api/students` |
| Course and semester management, teacher assignment, enrollments | ✅ | `pages/courses/*`, `/api/courses`, `/api/terms`, `/api/courses/{id}/enrollments` |
| Assignment management (title, course, max marks, deadline) | ✅ | `CourseAssignmentsTab.tsx`, `AssignmentPage.tsx`, `/api/assignments` |
| Submission tracking (Not Submitted / Submitted / Late / Graded, marks, comments) | ✅ | `AssignmentPage.tsx`, `PUT /api/assignments/{id}/submissions/{student}` |
| Attendance: daily Present / Absent / Leave, percentage, history | ✅ | `CourseAttendanceTab.tsx`, `/api/courses/{id}/attendance` |
| Examinations: name, subject, max marks, marks, percentage, remarks | ✅ | `CourseExamsTab.tsx`, `ExamPage.tsx`, `/api/exams` |
| Student views of own assignments, attendance and exams | ✅ | `pages/student/MyRecordsPages.tsx` |
| All modules on PostgreSQL with RLS | ✅ | migration + `backend/tests/test_m2_records.py` |

### Completion tests

| Test | Automated coverage | Live Supabase check |
| --- | --- | --- |
| Create, update and view students | `test_admin_creates_views_and_updates_a_student`, validation and duplicate tests, `records.test.tsx` | `verify_milestone2.py` |
| Create assignments and record submissions | `test_assignment_lifecycle_and_submission_statuses`, `test_moving_deadline_recalculates_late_flags`, `records.test.tsx` | `verify_milestone2.py` |
| Record attendance and calculate percentages | `test_attendance_recording_and_percentages`, `records.test.tsx` | `verify_milestone2.py` |
| Enter examination results | `test_exam_results_and_percentages`, `records.test.tsx` | `verify_milestone2.py` |
| Data persists after refreshing | every API test reads back in a new request/transaction | `verify_milestone2.py` |
| Role-based access to academic records | `test_*permissions*`, `test_directory_scoped_by_role`, `test_students_cannot_write_academic_records`, `test_students_and_other_teachers_cannot_read_others_records`, `records.test.tsx` | `verify_milestone2.py` (API and Supabase REST) |

### Design decisions

- Student records no longer need a login; a confirmed sign-up with the same email links the account.
- Teachers (not students) record submissions. Students see their status, marks and comments.
- Attendance percentage excludes approved leave.
