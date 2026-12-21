import { Link } from 'react-router'
import { BookOpen } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { Alert, Card, EmptyState, PageHeader, Spinner } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { CourseSummary } from '../../types'
import { StudentAnalytics } from '../analytics/StudentAnalytics'
import { CheckInCard } from './CheckInCard'

export function StudentDashboard() {
  const { profile } = useAuth()
  const { data: courses, error, loading } = useApi<CourseSummary[]>('/api/student/courses')
  const student = profile?.student

  return (
    <>
      <PageHeader
        title={`Hello, ${profile?.full_name?.split(' ')[0] || 'Student'}`}
        description={
          student
            ? [student.student_code, student.semester ? `Semester ${student.semester}` : null, student.enrollment_year ? `Enrolled ${student.enrollment_year}` : null]
                .filter(Boolean)
                .join(' · ')
            : 'Your academic dashboard'
        }
        actions={
          student && (
            <Link to={`/students/${student.id}`} className="text-sm font-medium text-indigo-600 hover:text-indigo-700">
              View my full academic record →
            </Link>
          )
        }
      />
      {student ? (
        <>
          <CheckInCard />
          <StudentAnalytics endpoint="/api/analytics/me" self />
        </>
      ) : (
        <Alert tone="info">Your account is not linked to a student record yet. Ask your administrator to check your email address.</Alert>
      )}
      <Card className="mt-6">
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
