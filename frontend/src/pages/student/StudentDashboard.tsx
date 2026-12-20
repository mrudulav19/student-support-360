import { Link } from 'react-router'
import { BookOpen, CalendarDays, IdCard, Layers } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { Alert, Card, EmptyState, PageHeader, Spinner, StatCard } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { CourseSummary } from '../../types'

export function StudentDashboard() {
  const { profile } = useAuth()
  const { data: courses, error, loading } = useApi<CourseSummary[]>('/api/student/courses')
  const student = profile?.student

  return (
    <>
      <PageHeader
        title={`Hello, ${profile?.full_name?.split(' ')[0] || 'Student'}`}
        description="Your student record and courses"
        actions={
          student && (
            <Link to={`/students/${student.id}`} className="text-sm font-medium text-indigo-600 hover:text-indigo-700">
              View my full academic record →
            </Link>
          )
        }
      />
      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Student ID" value={<span className="text-lg">{student?.student_code ?? '—'}</span>} icon={IdCard} />
        <StatCard label="Semester" value={student?.semester ?? '—'} icon={Layers} />
        <StatCard label="Enrollment year" value={student?.enrollment_year ?? '—'} icon={CalendarDays} />
        <StatCard label="Courses" value={courses?.length ?? '—'} icon={BookOpen} />
      </div>
      <Card>
        <h2 className="mb-4 font-semibold">My courses</h2>
        {loading && <Spinner />}
        {error && <Alert tone="error">{error}</Alert>}
        {courses && courses.length === 0 && (
          <EmptyState icon={BookOpen} title="You are not enrolled in any courses yet" description="Your institution's administrator manages enrollments." />
        )}
        {courses && courses.length > 0 && (
          <ul className="divide-y divide-slate-100">
            {courses.map((c) => (
              <li key={c.id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="font-medium text-slate-900">
                    <span className="mr-2 text-xs font-semibold text-indigo-600">{c.code}</span>
                    {c.title}
                  </p>
                  <p className="text-sm text-slate-500">{c.teacher_name ? `Taught by ${c.teacher_name}` : 'Teacher not assigned'}</p>
                </div>
                <span className="text-sm capitalize text-slate-600">
                  {c.credits} credits · {c.enrollment_status}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  )
}
