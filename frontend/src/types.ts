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
