import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { AlertTriangle, ArrowLeft, BarChart3, BookOpen, CalendarCheck, ClipboardList, GraduationCap, Pencil } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { PercentBadge, StatusBadge, Tabs } from '../../components/data'
import { Alert, Button, Card, EmptyState, Spinner, StatCard } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { StudentDetail } from '../../types'
import { StudentAssignmentsPanel, StudentAttendancePanel, StudentExamsPanel } from '../academics/StudentRecordPanels'
import { StudentFormModal } from './StudentFormModal'

type Tab = 'courses' | 'assignments' | 'attendance' | 'exams'

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{value || '—'}</dd>
    </div>
  )
}

export function StudentProfilePage() {
  const { studentId = '' } = useParams()
  const { profile } = useAuth()
  const { data: student, error, loading, setData } = useApi<StudentDetail>(`/api/students/${encodeURIComponent(studentId)}`)
  const [tab, setTab] = useState<Tab>('courses')
  const [editing, setEditing] = useState(false)

  if (loading && !student) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!student) return null
  const s = student.summary

  return (
    <>
      {profile?.role !== 'student' && (
        <Link to="/students" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
          <ArrowLeft className="h-4 w-4" aria-hidden /> Student directory
        </Link>
      )}
      <Card className="mb-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="font-mono text-xs text-slate-500">{student.student_code}</p>
            <h1 className="text-2xl font-semibold tracking-tight">{student.full_name}</h1>
            <p className="text-sm text-slate-500">{student.email}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <StatusBadge status={student.account_status} />
              <StatusBadge status={student.has_account ? 'active' : 'inactive'} label={student.has_account ? 'Has login' : 'No login yet'} />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to={profile?.role === 'student' ? '/student' : `/students/${student.id}/dashboard`}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
            >
              <BarChart3 className="h-4 w-4" aria-hidden /> View dashboard
            </Link>
            {profile?.role !== 'student' && (
              <Link
                to={`/warnings/students/${student.id}`}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
              >
                <AlertTriangle className="h-4 w-4" aria-hidden /> Early warning
              </Link>
            )}
            {student.can_edit && (
              <Button variant="secondary" onClick={() => setEditing(true)}>
                <Pencil className="h-4 w-4" aria-hidden /> Edit profile
              </Button>
            )}
          </div>
        </div>
        <dl className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Field label="Course" value={student.program} />
          <Field label="Department" value={student.department} />
          <Field label="Semester" value={student.semester} />
          <Field label="Enrollment year" value={student.enrollment_year} />
        </dl>
      </Card>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Attendance" value={<PercentBadge value={s.attendance_percentage} />} icon={CalendarCheck} />
        <StatCard label="Assignment average" value={<PercentBadge value={s.assignment_average} />} icon={ClipboardList} />
        <StatCard label="Examination average" value={<PercentBadge value={s.exam_average} />} icon={GraduationCap} />
        <StatCard
          label="Submitted / missing"
          value={
            <span>
              {s.submitted_assignments}
              <span className="text-slate-400"> / </span>
              <span className={s.missing_assignments ? 'text-rose-700' : ''}>{s.missing_assignments}</span>
            </span>
          }
          icon={BookOpen}
        />
      </div>

      <Tabs
        tabs={[
          { id: 'courses', label: `Courses (${student.courses.length})` },
          { id: 'assignments', label: 'Assignments' },
          { id: 'attendance', label: 'Attendance' },
          { id: 'exams', label: 'Examinations' },
        ]}
        active={tab}
        onChange={setTab}
      />
      {tab === 'courses' &&
        (student.courses.length === 0 ? (
          <EmptyState icon={BookOpen} title="Not enrolled in any courses" description="Enroll students from a course page." />
        ) : (
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {student.courses.map((c) => (
              <li key={c.id} className="flex items-center justify-between px-4 py-3">
                <div>
                  <p className="font-medium">
                    <span className="mr-2 text-xs font-semibold text-indigo-600">{c.code}</span>
                    {c.title}
                  </p>
                  <p className="text-sm text-slate-500">{c.teacher_name ? `Taught by ${c.teacher_name}` : 'Teacher not assigned'}</p>
                </div>
                {profile?.role !== 'student' && (
                  <Link to={`/courses/${c.id}`} className="text-sm font-medium text-indigo-600 hover:text-indigo-700">
                    Open course →
                  </Link>
                )}
              </li>
            ))}
          </ul>
        ))}
      {tab === 'assignments' && <StudentAssignmentsPanel studentId={student.id} />}
      {tab === 'attendance' && <StudentAttendancePanel studentId={student.id} />}
      {tab === 'exams' && <StudentExamsPanel studentId={student.id} />}

      <StudentFormModal open={editing} onClose={() => setEditing(false)} student={student} onSaved={(saved) => setData(saved)} />
    </>
  )
}
