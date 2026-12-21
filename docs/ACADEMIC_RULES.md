# Academic record rules

How Student Support 360 stores and calculates academic data (Milestone 2).
Every number on a dashboard comes from these rules. They live in
`backend/app/academics.py` and the validation triggers in
`supabase/migrations/20261220000000_academic_records.sql`.

## Student records

| Field | Notes |
| --- | --- |
| Student ID | Unique. Generated (`STU1000`, `STU1001`, …) unless an administrator enters one: 2–30 letters, digits or hyphens. |
| Full name, Email | Email is unique (case-insensitive). |
| Course | The degree programme, e.g. *B.Tech Computer Science*. Subjects are the courses the student is enrolled in. |
| Department, Semester (1–12), Enrollment year | |
| Account status | Active, Inactive, Suspended or Graduated. |

A student record can exist **before** the student has a login. When someone signs up with the same email
**and confirms it**, their account is linked to the waiting record. Until it is confirmed, it is not linked,
so nobody can claim another student's record by typing their email. Keep *Confirm email* on in production.

## Semesters

- **Semester (level)**: the 1–12 level of a student or course.
- **Academic semester**: a calendar period such as *Odd Semester 2026-27*, with start and end dates and a status
  (Upcoming, Active, Completed). Courses can belong to one.

## Assignments

| Status | Meaning |
| --- | --- |
| Not Submitted | Nothing recorded yet. |
| Submitted | Recorded at or before the deadline. |
| Late Submission | Recorded after the deadline. Set automatically from the submission time. |
| Graded | Marks entered. The submission keeps its *late* flag. |

- **Missing assignment:** the deadline has passed and the status is still *Not Submitted*.
- **Late submissions** count every submission made after its deadline, including ones later graded.
- Marks must be between 0 and the assignment's maximum. *Graded* needs marks.
- Moving a deadline re-checks every submission's late flag.
- **Assignment average** = mean of (marks ÷ maximum × 100) over graded work.

## Attendance

- One record per student, course and day: **Present**, **Absent** or **Leave**. Saving a day again corrects it rather than duplicating it.
- No future dates. Only enrolled students.
- **Attendance percentage = present ÷ (present + absent) × 100.** Approved leave is left out, so it neither helps nor hurts.

## Examinations

- Each examination belongs to a course (its subject) and has a name, date and maximum marks.
- **Percentage** = marks obtained ÷ maximum × 100. **Examination average** = mean of those percentages.
- Lowering an assignment's or exam's maximum below a mark already recorded is refused.

## Dashboards (Milestone 3)

Dashboards use exactly the rules above, so a student's dashboard always matches their profile summary.

- **Overall academic performance** = 40% assignment average + 40% examination average + 20% attendance percentage.
  When one part has no data yet, the weights of the remaining parts are scaled up (for example, no marks yet
  means attendance alone).
- **Performance bands** (shown with an icon and a label, never colour alone):
  **Good** 75% and above, **Satisfactory** 50% to 74.9%, **Needs improvement** below 50%.
- **Class averages** on the teacher and administrator dashboards pool every record in the selected courses:
  class assignment average = mean of every marked assignment percentage, class attendance =
  all present ÷ (all present + all absent), class exam average = mean of every exam percentage.
  Only active enrollments of active student records count.
- **Submission rate** = submitted, late or graded ÷ all student-assignment pairs whose deadline has passed.
- **Students requiring attention** (simple fixed thresholds for now; Milestone 4 replaces them with the
  configurable early-warning engine): attendance below 75%, two or more missing assignments, or an
  assignment or exam average below 50%. Every flag shows its reasons.
- **Trend charts** group by week (Monday start). The progress chart shows running averages at the end of each
  week, so it reflects everything recorded up to that point.
- **Filters:** *Semester* is the academic term; *Subject* is the course. Both are optional and stay in the URL.

## Who can do what

| | Administrator | Teacher | Student |
| --- | --- | --- | --- |
| Student records | Create, edit, view all | View students in own courses | View own |
| Courses, semesters, enrollments | Manage | View own courses | View enrolled courses |
| Assignments, attendance, exams | Manage in any course | Manage in own courses | View own records |
| Dashboards and analytics | All courses and students | Own courses and their students | Own dashboard only |

These rules are enforced three times: in the React routes, in the FastAPI endpoints, and by PostgreSQL
Row Level Security, so a direct call to Supabase cannot bypass them.
