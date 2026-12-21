# Milestone tracker

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project setup and authentication | ✅ Complete (live check 17/17 on 2026-12-20) |
| 2 | Student management and academic records | ✅ Complete (checked and approved by Mrudula, 2026-12-21) |
| 3 | Student academic dashboard and analytics | ✅ Complete (approved by Mrudula, 2026-12-21; live check `verify_milestone3` still to be reported) |
| 4 | Early warning and intervention engine | ✅ Built and tested locally; awaiting live check and approval |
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

## Milestone 3: Student academic dashboard and analytics

Rules and formulas: [ACADEMIC_RULES.md](ACADEMIC_RULES.md#dashboards-milestone-3). No database migration: dashboards read the Milestone 2 tables under RLS.

| Task | Status | Where |
| --- | --- | --- |
| Student dashboard: total, submitted, missing and late assignments; assignment average; attendance %; exam average; upcoming deadlines; overall performance | ✅ | `pages/analytics/StudentAnalytics.tsx`, `GET /api/analytics/me` |
| Teacher dashboard: assigned students, average assignment / attendance / exam, missing-assignment statistics, students requiring attention | ✅ | `pages/analytics/TeachingAnalytics.tsx`, `GET /api/analytics/teaching` |
| Recharts: assignment performance, attendance trend, examination performance, overall progress | ✅ | `pages/analytics/components.tsx` (each chart has a table view) |
| Filter by subject and semester | ✅ | `FilterBar`, `term_id` / `course_id` query parameters |
| Recent academic activity | ✅ | `ActivityList`, `recent_activity` in both endpoints |
| Clear visual indicators | ✅ | performance bands with icon + label, coloured tile edges, 75% attendance target line |
| Empty states | ✅ | every chart, list and dashboard |
| Students only see their own records | ✅ | `/api/analytics/me` uses the caller's own record; staff-only `/api/analytics/students/{id}`; RLS |
| Responsive layouts | ✅ | checked at 1280px and 390px |
| Extra: administrator analytics page across all courses; staff can open any visible student's dashboard | ✅ | `/analytics`, `/students/:id/dashboard` |
| Demo data: struggling students (low attendance, failing marks, missing work, declining) | ✅ | `scripts/seed_demo.py` (Noah, Aisha, Leo, Zara, Omar) |

### Completion tests

| Test | Automated coverage | Live Supabase check |
| --- | --- | --- |
| Dashboard values match database records | `test_m3_analytics.py::test_student_dashboard_values_match_hand_calculation`, `test_missing_and_late_are_counted_correctly` (cross-checks SQL), `test_dashboard_matches_profile_summary` | `verify_milestone3.py` |
| Charts update when academic data changes | `test_charts_update_when_records_change` | `verify_milestone3.py` |
| Missing assignments are counted correctly | `test_missing_and_late_are_counted_correctly`, `test_teacher_dashboard_values`, `test_summary_rules_leave_and_unsubmitted_future_work` | `verify_milestone3.py` |
| Attendance and grade calculations are accurate | `test_teacher_dashboard_values`, `test_overall_performance_weights_and_missing_parts`, `test_attendance_trend_and_progress_are_weekly_and_cumulative` | `verify_milestone3.py` |
| Students cannot view another student's dashboard | `test_students_cannot_view_another_students_dashboard`, `test_teachers_only_see_their_own_courses`, `analytics.test.tsx` | `verify_milestone3.py` |

### Design decisions

- "Semester" in the filters is the academic term (for example *Odd Semester 2026-27*); "subject" is the course.
- "Students requiring attention" uses fixed thresholds until Milestone 4's configurable engine replaces it.
- Colours follow a colour-blind-checked palette; status is never shown by colour alone.

## Milestone 4: Early warning and intervention engine

Methodology, rules, points and defaults: [EARLY_WARNING.md](EARLY_WARNING.md). Migration: `supabase/migrations/20261221000000_early_warning.sql`.

| Task | Status | Where |
| --- | --- | --- |
| Assignment indicators: multiple missing, repeated late, low average, declining | ✅ | `backend/app/warnings.py::evaluate` |
| Attendance indicators: below threshold, repeated absences, declining | ✅ | same |
| Examination indicators: low scores, repeated poor results, declining | ✅ | same |
| Categories On Track / Needs Attention / Support Recommended | ✅ | score + number of areas |
| Transparent rules-based scoring; exact reasons for every warning | ✅ | each indicator carries points and a reason |
| Configurable thresholds | ✅ | `warning_settings`, `/warnings/settings` (administrators edit, teachers read) |
| Several indicators together; no warning from one isolated low score | ✅ | `min_results`, `support_min_areas` |
| Recalculate when records change | ✅ | triggers queue students; API re-evaluates after writes and on view |
| Warning history | ✅ | `warning_history`, shown on the student's warning page |
| Teachers acknowledge warnings | ✅ | `acknowledge_warning()`, reset when the warning changes |
| Suggested action | ✅ | category + per-area suggestions |
| Interventions: view flagged students, filter by category, explanations, notes, follow-ups, statuses | ✅ | `/warnings`, `/warnings/students/:id`, `/interventions` |
| Teacher dashboard "requiring attention" now uses the engine | ✅ | `analytics.teaching_dashboard` |
| Students' gentle check-in on their dashboard | ✅ | `GET /api/warnings/me`, `pages/student/CheckInCard.tsx` |

### Completion tests

| Test | Automated coverage | Live Supabase check |
| --- | --- | --- |
| Healthy indicators are On Track | `test_m4_warnings.py::test_healthy_student_is_on_track`, `test_new_students_start_on_track` | `verify_milestone4.py` |
| One missing assignment does not trigger the highest warning | `test_one_missing_assignment_does_not_trigger_a_warning`, `test_one_isolated_low_score_is_not_a_warning` | `verify_milestone4.py` |
| Multiple missing assignments generate an appropriate warning | `test_multiple_missing_assignments_generate_an_appropriate_warning` | `verify_milestone4.py` |
| Low attendance triggers an attendance warning | `test_low_attendance_triggers_an_attendance_warning` | `verify_milestone4.py` |
| Declining examination performance is detected | `test_declining_examination_performance_is_detected` | `verify_milestone4.py` |
| Multiple persistent indicators can produce Support Recommended | `test_multiple_persistent_indicators_produce_support_recommended` (the Alex Morgan example) | `verify_milestone4.py` |
| Updating student records recalculates warning status | `test_updating_records_recalculates_the_warning`, `test_changes_made_outside_the_api_are_picked_up` | `verify_milestone4.py` |
| Also: acknowledgements, interventions, thresholds, privacy | `test_teachers_acknowledge_…`, `test_intervention_lifecycle`, `test_only_administrators_change_thresholds`, `test_students_and_other_teachers_cannot_see_…`, `warnings.test.tsx` | `verify_milestone4.py` |

### Design decisions

- Students see a **gentle check-in** on their dashboard (plain reasons and tips, no category label, score or notes); approved by Mrudula 2026-12-21. Full warnings and intervention notes stay staff-only.
- A warning covers the student's whole record (all active courses), so every teacher of the student sees the same category.
- Changing thresholds re-evaluates every student immediately.
