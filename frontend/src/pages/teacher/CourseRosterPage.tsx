import { Link, useParams } from 'react-router'
import { ArrowLeft, Users } from 'lucide-react'
import { Alert, EmptyState, PageHeader, Spinner } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { CourseSummary, RosterEntry } from '../../types'

export function CourseRosterPage() {
  const { courseId = '' } = useParams()
  const courses = useApi<CourseSummary[]>('/api/teacher/courses')
  const roster = useApi<RosterEntry[]>(`/api/teacher/courses/${encodeURIComponent(courseId)}/students`)
  const course = courses.data?.find((c) => c.id === courseId)

  return (
    <>
      <Link to="/teacher" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" aria-hidden /> My courses
      </Link>
      <PageHeader title={course ? `${course.code} · ${course.title}` : 'Course roster'} description="Students enrolled in this course" />
      {roster.loading && <Spinner />}
      {roster.error && <Alert tone="error">{roster.error}</Alert>}
      {roster.data && roster.data.length === 0 && <EmptyState icon={Users} title="No students enrolled yet" />}
      {roster.data && roster.data.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Student ID</th>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Semester</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {roster.data.map((s) => (
                <tr key={s.student_id}>
                  <td className="px-4 py-3 font-mono text-xs">{s.student_code}</td>
                  <td className="px-4 py-3 font-medium">{s.full_name || '—'}</td>
                  <td className="px-4 py-3 text-slate-600">{s.email}</td>
                  <td className="px-4 py-3">{s.semester ?? '—'}</td>
                  <td className="px-4 py-3 capitalize">{s.enrollment_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
