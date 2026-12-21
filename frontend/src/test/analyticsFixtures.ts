import type { StudentDashboardData, TeachingDashboardData } from '../types'

const filters = {
  terms: [
    { id: 'term-1', name: 'Odd Semester 2026-27' },
    { id: 'term-0', name: 'Even Semester 2025-26' },
  ],
  courses: [
    { id: 'c-1', code: 'CS201', title: 'Data Structures', term_id: 'term-1' },
    { id: 'c-2', code: 'MA201', title: 'Linear Algebra', term_id: 'term-1' },
    { id: 'c-0', code: 'CS101', title: 'Introduction to Programming', term_id: 'term-0' },
  ],
}

const emptySummary = {
  total_assignments: 0,
  submitted_assignments: 0,
  missing_assignments: 0,
  late_submissions: 0,
  assignment_average: null,
  attendance_sessions: 0,
  present: 0,
  absent: 0,
  leave: 0,
  attendance_percentage: null,
  exams_taken: 0,
  exam_average: null,
}

export const emptyStudentDashboard: StudentDashboardData = {
  filters,
  summary: emptySummary,
  overall_performance: null,
  performance_band: null,
  upcoming: [],
  assignment_chart: [],
  attendance_trend: [],
  exam_chart: [],
  progress: [],
  recent_activity: [],
}

export const studentDashboard: StudentDashboardData = {
  filters,
  summary: {
    total_assignments: 6,
    submitted_assignments: 3,
    missing_assignments: 3,
    late_submissions: 1,
    assignment_average: 52.5,
    attendance_sessions: 20,
    present: 12,
    absent: 6,
    leave: 2,
    attendance_percentage: 66.7,
    exams_taken: 2,
    exam_average: 47,
  },
  overall_performance: 53.1,
  performance_band: 'satisfactory',
  upcoming: [
    {
      assignment_id: 'a-9',
      title: 'CS201 Assignment 4',
      course_code: 'CS201',
      due_at: '2026-12-27T17:00:00Z',
      max_marks: 20,
      status: 'not_submitted',
    },
  ],
  assignment_chart: [
    {
      assignment_id: 'a-1',
      title: 'CS201 Assignment 1',
      course_code: 'CS201',
      due_at: '2026-11-26T17:00:00Z',
      status: 'graded',
      percentage: 55,
    },
    {
      assignment_id: 'a-2',
      title: 'CS201 Assignment 2',
      course_code: 'CS201',
      due_at: '2026-12-06T17:00:00Z',
      status: 'missing',
      percentage: null,
    },
  ],
  attendance_trend: [
    { week_start: '2026-11-23', present: 4, absent: 1, leave: 0, percentage: 80 },
    { week_start: '2026-11-30', present: 2, absent: 3, leave: 0, percentage: 40 },
  ],
  exam_chart: [{ exam_id: 'e-1', name: 'Unit Test 1', course_code: 'CS201', exam_date: '2026-11-29', percentage: 52 }],
  progress: [{ week_start: '2026-11-23', assignment_average: 55, exam_average: 52, attendance_percentage: 80, overall: 58.8 }],
  recent_activity: [
    { kind: 'missing', date: '2026-12-06', course_code: 'CS201', text: 'CS201 Assignment 2 was not submitted by the deadline' },
    { kind: 'exam', date: '2026-11-29', course_code: 'CS201', text: 'Unit Test 1: 26/50 (52%)' },
  ],
}

export const emptyTeachingDashboard: TeachingDashboardData = {
  filters,
  stats: {
    total_students: 0,
    assignment_average: null,
    attendance_average: null,
    exam_average: null,
    overall_average: null,
    missing_assignments: 0,
    students_with_missing: 0,
    late_submissions: 0,
    submission_rate: null,
    students_requiring_attention: 0,
  },
  students: [],
  missing_by_assignment: [],
  assignment_chart: [],
  attendance_trend: [],
  exam_chart: [],
  progress: [],
  recent_activity: [],
}

export const teachingDashboard: TeachingDashboardData = {
  filters,
  stats: {
    total_students: 2,
    assignment_average: 68.4,
    attendance_average: 81.2,
    exam_average: 63,
    overall_average: 68.8,
    missing_assignments: 3,
    students_with_missing: 1,
    late_submissions: 2,
    submission_rate: 75,
    students_requiring_attention: 1,
  },
  students: [
    {
      student_id: 'st-1',
      full_name: 'Alex Morgan',
      student_code: 'STU1001',
      course_codes: 'CS201',
      assignment_average: 45,
      attendance_percentage: 62,
      exam_average: 48,
      missing_assignments: 3,
      late_submissions: 1,
      overall_performance: 49.6,
      performance_band: 'needs_improvement',
      reasons: ['Attendance 62.0% (below 75%)', '3 missing assignments', 'Assignment average 45.0% (below 50%)'],
    },
    {
      student_id: 'st-2',
      full_name: 'Sam Patel',
      student_code: 'STU1002',
      course_codes: 'CS201',
      assignment_average: 84,
      attendance_percentage: 95,
      exam_average: 82,
      missing_assignments: 0,
      late_submissions: 0,
      overall_performance: 85.4,
      performance_band: 'good',
      reasons: [],
    },
  ],
  missing_by_assignment: [
    {
      assignment_id: 'a-2',
      title: 'CS201 Assignment 2',
      course_code: 'CS201',
      due_at: '2026-12-06T17:00:00Z',
      missing: 1,
      expected: 2,
    },
  ],
  assignment_chart: [
    {
      assignment_id: 'a-1',
      title: 'CS201 Assignment 1',
      course_code: 'CS201',
      due_at: '2026-11-26T17:00:00Z',
      average: 68.4,
      submission_rate: 100,
    },
  ],
  attendance_trend: [{ week_start: '2026-11-23', present: 9, absent: 1, leave: 0, percentage: 90 }],
  exam_chart: [
    {
      exam_id: 'e-1',
      name: 'Unit Test 1',
      course_code: 'CS201',
      exam_date: '2026-11-29',
      average: 63,
      highest: 82,
      lowest: 44,
      results_entered: 2,
      expected: 2,
    },
  ],
  progress: [{ week_start: '2026-11-23', assignment_average: 68.4, exam_average: 63, attendance_percentage: 90, overall: 70.6 }],
  recent_activity: [{ kind: 'absent', date: '2026-12-18', course_code: 'CS201', text: 'Alex Morgan: Marked absent' }],
}
