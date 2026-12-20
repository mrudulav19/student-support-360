import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { ArrowLeft } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { Tabs } from '../../components/data'
import { Alert, Card, Spinner } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { Course } from '../../types'
import { CourseAssignmentsTab } from './CourseAssignmentsTab'
import { CourseAttendanceTab } from './CourseAttendanceTab'
import { CourseExamsTab } from './CourseExamsTab'
import { CourseStudentsTab } from './CourseStudentsTab'

type Tab = 'students' | 'assignments' | 'attendance' | 'exams'

export function CourseDetailPage() {
  const { courseId = '' } = useParams()
  const { profile } = useAuth()
  const { data: course, error, loading, reload } = useApi<Course>(`/api/courses/${encodeURIComponent(courseId)}`)
  const [tab, setTab] = useState<Tab>('students')
  const back = profile?.role === 'teacher' ? { to: '/teacher', label: 'My courses' } : { to: '/courses', label: 'Courses' }

  if (loading && !course) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!course) return null
  if (!course.can_manage) return <Alert tone="error">Only this course's teacher or an administrator can manage it.</Alert>

  return (
    <>
      <Link to={back.to} className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" aria-hidden /> {back.label}
      </Link>
      <Card className="mb-6">
        <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">{course.code}</p>
        <h1 className="text-2xl font-semibold tracking-tight">{course.title}</h1>
        <p className="mt-1 text-sm text-slate-500">
          {[
            course.department,
            course.semester ? `Semester ${course.semester}` : null,
            `${course.credits} credits`,
            course.term_name,
            course.teacher_name ? `Teacher: ${course.teacher_name}` : 'No teacher assigned',
            `${course.enrolled_count} students`,
          ]
            .filter(Boolean)
            .join(' · ')}
        </p>
      </Card>
      <Tabs
        tabs={[
          { id: 'students', label: 'Students' },
          { id: 'assignments', label: 'Assignments' },
          { id: 'attendance', label: 'Attendance' },
          { id: 'exams', label: 'Examinations' },
        ]}
        active={tab}
        onChange={setTab}
      />
      {tab === 'students' && <CourseStudentsTab courseId={course.id} isAdmin={profile?.role === 'admin'} onChanged={reload} />}
      {tab === 'assignments' && <CourseAssignmentsTab courseId={course.id} />}
      {tab === 'attendance' && <CourseAttendanceTab courseId={course.id} />}
      {tab === 'exams' && <CourseExamsTab courseId={course.id} />}
    </>
  )
}
