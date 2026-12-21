# Early warning methodology

Student Support 360 flags students who **may benefit from support**. A warning is a prompt for a
supportive conversation, **not a prediction that a student will drop out**, and never a diagnosis.
Teachers and administrators see the full warning. Students see only a gentle check-in on their own
dashboard (see below), never a category label, a score or intervention notes.

The engine is a transparent, rules-based score (`backend/app/warnings.py`). There is no machine
learning: every point comes from a rule below, and every rule that fires is shown with its exact
reason (for example *"Attendance is 62%, below the configured threshold of 75%"*).

## Inputs

For each student, every **active enrollment** is considered (all of the student's courses):

- Assignments: deadline, status, marks. *Missing* = deadline passed and not submitted. *Late* = submitted after the deadline.
- Attendance: present / absent / leave. Percentage = present ÷ (present + absent); leave is not counted.
- Examinations: percentage per result.

## Rules and points

All numbers in *italics* are configurable by an administrator on **Early warnings → Thresholds and rules**
(table `public.warning_settings`). Defaults are shown.

| Area | Rule | Points |
| --- | --- | --- |
| Assignments | *2* or more missing assignments | 2 |
| Assignments | *4* or more missing (serious) | 3 instead of 2 |
| Assignments | *3* or more late submissions | 1 |
| Assignments | Average below *50%*, with at least *2* marked assignments | 2 |
| Assignments | Declining: the latest half of marks average *10* points or more below the earlier ones (3+ marks) | 1 |
| Attendance | Below *75%*, once at least *5* sessions are recorded | 2 |
| Attendance | Below *60%* (serious) | 3 instead of 2 |
| Attendance | *3* or more absences in the last *14* days | 1 |
| Attendance | Declining: the last *14* days are *10* points or more below the time before (3+ sessions in each) | 1 |
| Examinations | Average below the *50%* academic benchmark, with at least *2* results | 2 |
| Examinations | *2* or more results below *50%* (repeated poor results) | 1 |
| Examinations | Declining: the latest half of results average *10* points or more below the earlier ones (2+ results) | 1 |

## Categories

| Category | When |
| --- | --- |
| **Support Recommended** | score ≥ *6* **and** at least *2* areas (assignments, attendance, examinations) flagged |
| **Needs Attention** | score ≥ *2* |
| **On Track** | otherwise |

Why this avoids over-flagging:

- One missing assignment scores nothing. One low exam score scores nothing (averages need *2* results).
- A single area, however bad, stops at Needs Attention: Support Recommended needs several persistent indicators together.

**Worked example (from the brief).** Alex Morgan: attendance 62%, assignment average 55%, 4 missing
assignments, exam average 48% over 2 exams.
Attendance below 75% (+2) · 4 missing assignments, serious (+3) · exam average below 50% (+2) ·
repeated poor results if both exams are below 50% (+1). Score 7–8 across 3 areas → **Support Recommended**.
The assignment average of 55% is above the 50% benchmark, so it adds nothing.

## Suggested actions

- **Support Recommended:** "Arrange a supportive conversation with the student to understand their
  circumstances and identify appropriate academic assistance."
- **Needs Attention:** check in about the flagged areas and offer practical help.
- Plus one practical suggestion for each flagged area (attendance, assignments, examinations).

## Recalculation and history

- Any change to submissions, attendance, exam results, assignments, exams or enrollments queues the
  affected students (database triggers, so changes made directly in Supabase count too).
- The API re-evaluates queued students right after each change it saves, and re-evaluates the
  students on screen whenever the warnings list, a student's warning or the teacher dashboard is opened
  (so a deadline that just passed counts immediately). Changing the thresholds re-evaluates everyone.
- Each time a student's category or set of reasons changes, a row is added to `warning_history`
  (with the previous category). Score-only changes update the current warning without a history row.
- **Acknowledging** records who acknowledged the warning and when. If the category or reasons change
  later, the acknowledgement is cleared so the new warning is seen.

## Interventions

Teachers of the student and administrators can record interventions (title, status, follow-up date)
and add notes. Statuses: **Pending**, **In Progress**, **Follow-up Scheduled** (needs a date),
**Resolved**. Notes are append-only and every status change is logged as a note.
Notes should stay factual and supportive: no health details and no counselling information.

## The student's check-in

Students cannot read the warning tables. `GET /api/warnings/me` reads only the caller's own result and
returns a redacted, encouraging summary, shown at the top of the student dashboard:

- **On track:** "You're on track", with a short positive message.
- **Otherwise** (Needs Attention and Support Recommended look the same to the student): "A few things to
  look at", one plain sentence per rule that fired (for example *"Your attendance is 62%. Aim for at
  least 75%."*) and one practical tip per area, with a reminder that teachers can help.

No category name, score, points, acknowledgement, history or intervention notes are ever sent to students.

## Who can see what

| | Administrator | Teacher | Student |
| --- | --- | --- | --- |
| Warnings, reasons, history | All students | Students in own courses | Own gentle check-in only |
| Interventions and notes | All | Students in own courses | No access |
| Thresholds | Read and change | Read | No access |

Enforced by the API and by Row Level Security. The engine reads a student's full record using the
database owner's connection (it must see every course), writes only to the warning tables, and the
results are always read back under the signed-in user's RLS.
