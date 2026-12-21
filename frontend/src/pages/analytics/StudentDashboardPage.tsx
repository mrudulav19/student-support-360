import { Link, useParams } from 'react-router'
import { ArrowLeft } from 'lucide-react'
import { PageHeader } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { StudentDetail } from '../../types'
import { StudentAnalytics } from './StudentAnalytics'

/** A student's dashboard as their teacher or an administrator sees it. */
export function StudentDashboardPage() {
  const { studentId = '' } = useParams()
  const id = encodeURIComponent(studentId)
  const { data: student } = useApi<StudentDetail>(`/api/students/${id}`)
  return (
    <>
      <Link to={`/students/${id}`} className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Student profile
      </Link>
      <PageHeader
        title={student ? `${student.full_name}: dashboard` : 'Student dashboard'}
        description={student ? `${student.student_code} · ${student.department || 'No department'}` : undefined}
      />
      <StudentAnalytics endpoint={`/api/analytics/students/${id}`} self={false} />
    </>
  )
}
