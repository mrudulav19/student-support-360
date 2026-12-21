export type Role = 'admin' | 'teacher' | 'student'

export const ROLES: Role[] = ['admin', 'teacher', 'student']

export const ROLE_LABELS: Record<Role, string> = {
  admin: 'Administrator',
  teacher: 'Teacher',
  student: 'Student',
}

export interface Profile {
  id: string
  email: string
  full_name: string
  role: Role
  created_at: string
}

export interface StudentRecord {
  id: string
  student_code: string
  department: string
  semester: number | null
  enrollment_year: number | null
  account_status: string
}

export interface TeacherRecord {
  id: string
  employee_code: string
  department: string
  designation: string
}

export interface Me extends Profile {
  student: StudentRecord | null
  teacher: TeacherRecord | null
}

export interface AdminStats {
  total_users: number
  admins: number
  teachers: number
  students: number
  courses: number
  enrollments: number
}

export interface CourseSummary {
  id: string
  code: string
  title: string
  department: string
  semester: number | null
  credits: number
  teacher_name: string | null
  enrolled_count: number | null
  enrollment_status: string | null
}

export interface RosterEntry {
  student_id: string
  student_code: string
  full_name: string
  email: string
  semester: number | null
  account_status: string
  enrollment_status: string
}

// ---------------------------------------------------------------------------
// Milestone 2: academic records
// ---------------------------------------------------------------------------
export type AccountStatus = 'active' | 'inactive' | 'suspended' | 'graduated'
export const ACCOUNT_STATUSES: AccountStatus[] = ['active', 'inactive', 'suspended', 'graduated']

export type TermStatus = 'upcoming' | 'active' | 'completed'
export const TERM_STATUSES: TermStatus[] = ['upcoming', 'active', 'completed']

export type SubmissionStatus = 'not_submitted' | 'submitted' | 'late' | 'graded'
export const SUBMISSION_STATUSES: SubmissionStatus[] = ['not_submitted', 'submitted', 'late', 'graded']
export const SUBMISSION_LABELS: Record<SubmissionStatus, string> = {
  not_submitted: 'Not Submitted',
  submitted: 'Submitted',
  late: 'Late Submission',
  graded: 'Graded',
}

export type AttendanceStatus = 'present' | 'absent' | 'leave'
export const ATTENDANCE_STATUSES: AttendanceStatus[] = ['present', 'absent', 'leave']

export interface StudentListItem {
  id: string
  student_code: string
  full_name: string
  email: string | null
  program: string
  department: string
  semester: number | null
  enrollment_year: number | null
  account_status: AccountStatus
  has_account: boolean
}

export interface AcademicSummary {
  total_assignments: number
  submitted_assignments: number
  missing_assignments: number
  late_submissions: number
  assignment_average: number | null
  attendance_sessions: number
  present: number
  absent: number
  leave: number
  attendance_percentage: number | null
  exams_taken: number
  exam_average: number | null
}

export interface EnrolledCourse {
  id: string
  code: string
  title: string
  teacher_name: string | null
  enrollment_status: string
}

export interface StudentDetail extends StudentListItem {
  courses: EnrolledCourse[]
  summary: AcademicSummary
  can_edit: boolean
}

export interface Term {
  id: string
  name: string
  start_date: string
  end_date: string
  status: TermStatus
  course_count: number
}

export interface Course {
  id: string
  code: string
  title: string
  department: string
  semester: number | null
  credits: number
  teacher_id: string | null
  teacher_name: string | null
  term_id: string | null
  term_name: string | null
  enrolled_count: number
  can_manage: boolean
}

export interface TeacherOption {
  id: string
  full_name: string
  email: string
  department: string
  designation: string
}

export interface RosterStudent {
  student_id: string
  student_code: string
  full_name: string
  email: string | null
  semester: number | null
  account_status: string
  enrollment_status: string
}

export interface Assignment {
  id: string
  course_id: string
  course_code: string
  title: string
  description: string
  max_marks: number
  due_at: string
  enrolled: number
  submitted: number
  late: number
  graded: number
  missing: number
  average_percentage: number | null
}

export interface Submission {
  student_id: string
  student_code: string
  full_name: string
  status: SubmissionStatus
  submitted_at: string | null
  is_late: boolean
  marks_obtained: number | null
  percentage: number | null
  teacher_comments: string
}

export interface AssignmentDetail extends Assignment {
  submissions: Submission[]
  can_manage: boolean
}

export interface StudentAssignment {
  id: string
  course_id: string
  course_code: string
  course_title: string
  title: string
  max_marks: number
  due_at: string
  status: SubmissionStatus
  is_missing: boolean
  is_late: boolean
  submitted_at: string | null
  marks_obtained: number | null
  percentage: number | null
  teacher_comments: string
}

export interface AttendanceSheetRow {
  student_id: string
  student_code: string
  full_name: string
  status: AttendanceStatus | null
  remarks: string
}

export interface AttendanceSheet {
  date: string
  rows: AttendanceSheetRow[]
}

export interface AttendanceStudentSummary {
  student_id: string
  student_code: string
  full_name: string
  present: number
  absent: number
  leave: number
  percentage: number | null
}

export interface AttendanceDay {
  date: string
  present: number
  absent: number
  leave: number
}

export interface CourseAttendance {
  students: AttendanceStudentSummary[]
  history: AttendanceDay[]
}

export interface StudentAttendance {
  overall_percentage: number | null
  courses: { course_id: string; course_code: string; course_title: string; present: number; absent: number; leave: number; percentage: number | null }[]
  records: { date: string; course_id: string; course_code: string; status: AttendanceStatus; remarks: string }[]
}

export interface Exam {
  id: string
  course_id: string
  course_code: string
  subject: string
  name: string
  max_marks: number
  exam_date: string
  results_entered: number
  enrolled: number
  average_percentage: number | null
}

export interface ExamResultRow {
  student_id: string
  student_code: string
  full_name: string
  marks_obtained: number | null
  percentage: number | null
  remarks: string
}

export interface ExamDetail extends Exam {
  results: ExamResultRow[]
  can_manage: boolean
}

export interface StudentExamResult {
  exam_id: string
  course_id: string
  course_code: string
  subject: string
  name: string
  exam_date: string
  max_marks: number
  marks_obtained: number | null
  percentage: number | null
  remarks: string
}

// ---------------------------------------------------------------- Milestone 3: analytics
export interface AnalyticsFilters {
  courses: { id: string; code: string; title: string; term_id: string | null }[]
  terms: { id: string; name: string }[]
}

export type PerformanceBand = 'good' | 'satisfactory' | 'needs_improvement'

export interface AttendancePoint {
  week_start: string
  present: number
  absent: number
  leave: number
  percentage: number | null
}

export interface ProgressPoint {
  week_start: string
  assignment_average: number | null
  exam_average: number | null
  attendance_percentage: number | null
  overall: number | null
}

export interface ActivityItem {
  kind: 'graded' | 'submitted' | 'late' | 'missing' | 'exam' | 'absent'
  date: string
  course_code: string
  text: string
}

export interface StudentDashboardData {
  filters: AnalyticsFilters
  summary: AcademicSummary
  overall_performance: number | null
  performance_band: PerformanceBand | null
  upcoming: { assignment_id: string; title: string; course_code: string; due_at: string; max_marks: number; status: string }[]
  assignment_chart: {
    assignment_id: string
    title: string
    course_code: string
    due_at: string
    status: string
    percentage: number | null
  }[]
  attendance_trend: AttendancePoint[]
  exam_chart: { exam_id: string; name: string; course_code: string; exam_date: string; percentage: number }[]
  progress: ProgressPoint[]
  recent_activity: ActivityItem[]
}

export interface StudentPerformance {
  student_id: string
  full_name: string
  student_code: string
  course_codes: string
  assignment_average: number | null
  attendance_percentage: number | null
  exam_average: number | null
  missing_assignments: number
  late_submissions: number
  overall_performance: number | null
  performance_band: PerformanceBand | null
  warning_category: WarningCategory | null
  reasons: string[]
}

export interface TeachingDashboardData {
  filters: AnalyticsFilters
  stats: {
    total_students: number
    assignment_average: number | null
    attendance_average: number | null
    exam_average: number | null
    overall_average: number | null
    missing_assignments: number
    students_with_missing: number
    late_submissions: number
    submission_rate: number | null
    students_requiring_attention: number
  }
  students: StudentPerformance[]
  missing_by_assignment: { assignment_id: string; title: string; course_code: string; due_at: string; missing: number; expected: number }[]
  assignment_chart: {
    assignment_id: string
    title: string
    course_code: string
    due_at: string
    average: number | null
    submission_rate: number | null
  }[]
  attendance_trend: AttendancePoint[]
  exam_chart: {
    exam_id: string
    name: string
    course_code: string
    exam_date: string
    average: number | null
    highest: number | null
    lowest: number | null
    results_entered: number
    expected: number
  }[]
  progress: ProgressPoint[]
  recent_activity: ActivityItem[]
}

// ---------------------------------------------------------------- Milestone 4: early warnings
export type WarningCategory = 'on_track' | 'needs_attention' | 'support_recommended'
export type InterventionStatus = 'pending' | 'in_progress' | 'follow_up_scheduled' | 'resolved'

export interface WarningIndicator {
  code: string
  area: 'assignments' | 'attendance' | 'exams'
  points: number
  reason: string
}

export interface WarningMetrics {
  assignment_average: number | null
  marked_assignments: number
  missing_assignments: number
  late_submissions: number
  total_assignments: number
  attendance_percentage: number | null
  present: number
  absent: number
  recent_absences: number
  exam_average: number | null
  exams_taken: number
}

export interface WarningSettings {
  attendance_threshold: number
  attendance_severe: number
  min_attendance_sessions: number
  recent_days: number
  repeated_absences: number
  missing_assignments: number
  missing_assignments_severe: number
  late_submissions: number
  assignment_benchmark: number
  exam_benchmark: number
  min_results: number
  decline_points: number
  needs_attention_score: number
  support_recommended_score: number
  support_min_areas: number
  updated_at: string
  can_edit: boolean
}

export interface StudentWarningRow {
  student_id: string
  full_name: string
  student_code: string
  course_codes: string
  category: WarningCategory
  score: number
  indicators: WarningIndicator[]
  metrics: WarningMetrics
  evaluated_at: string
  changed_at: string
  acknowledged_at: string | null
  acknowledged_by_name: string | null
  interventions: { open_count: number; latest_status: InterventionStatus | null; next_follow_up: string | null }
}

export interface WarningList {
  counts: Record<WarningCategory, number>
  students: StudentWarningRow[]
  filters: AnalyticsFilters
}

export interface InterventionNote {
  id: string
  body: string
  status_change: InterventionStatus | null
  author_name: string | null
  created_at: string
}

export interface Intervention {
  id: string
  student_id: string
  student_name: string | null
  student_code: string | null
  title: string
  status: InterventionStatus
  follow_up_date: string | null
  created_by_name: string | null
  created_at: string
  updated_at: string
  resolved_at: string | null
  notes: InterventionNote[]
}

export interface WarningHistoryItem {
  id: string
  category: WarningCategory
  previous_category: WarningCategory | null
  score: number
  indicators: WarningIndicator[]
  created_at: string
  acknowledged_at: string | null
  acknowledged_by_name: string | null
}

export interface StudentWarningDetail {
  student_id: string
  full_name: string
  student_code: string
  category: WarningCategory
  score: number
  indicators: WarningIndicator[]
  metrics: WarningMetrics
  suggested_actions: string[]
  evaluated_at: string
  changed_at: string
  acknowledged_at: string | null
  acknowledged_by_name: string | null
  history: WarningHistoryItem[]
  interventions: Intervention[]
  settings: WarningSettings
}

export interface StudentCheckIn {
  status: 'on_track' | 'check_in'
  headline: string
  message: string
  focus: { area: 'assignments' | 'attendance' | 'exams'; text: string }[]
  tips: string[]
  evaluated_at: string
}
