import { Link } from 'react-router'
import { BookOpen, GraduationCap, Users } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { Alert, Card, EmptyState, PageHeader, Spinner, StatCard } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { CourseSummary } from '../../types'
import { TeachingAnalytics } from '../analytics/TeachingAnalytics'

export function TeacherDashboard() {
  const { profile } = useAuth()
  const { data: courses, error, loading } = useApi<CourseSummary[]>('/api/teacher/courses')
  const totalStudents = courses?.reduce((sum, c) => sum + (c.enrolled_count ?? 0), 0) ?? 0

  return (
    <>
      <PageHeader
        title={`Welcome, ${profile?.full_name?.split(' ')[0] || 'Teacher'}`}
        description="How your students are doing across your courses"
      />
      <TeachingAnalytics scope="teacher" />
      <h2 className="mb-3 mt-8 text-lg font-semibold text-slate-900">My courses</h2>
      {loading && <Spinner />}
      {error && <Alert tone="error">{error}</Alert>}
      {courses && (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2">
            <StatCard label="Courses taught" value={courses.length} icon={BookOpen} />
            <StatCard label="Active enrollments" value={totalStudents} icon={Users} />
          </div>
          {courses.length === 0 ? (
            <EmptyState icon={BookOpen} title="No courses assigned yet" description="An administrator assigns courses to teachers." />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {courses.map((course) => (
                <Link key={course.id} to={`/courses/${course.id}`} className="group">
                  <Card className="h-full transition group-hover:border-indigo-300 group-hover:shadow">
                    <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">{course.code}</p>
                    <h2 className="mt-1 font-semibold text-slate-900">{course.title}</h2>
                    <p className="mt-1 text-sm text-slate-500">
                      {[course.department, course.semester ? `Semester ${course.semester}` : null, `${course.credits} credits`]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                    <p className="mt-3 flex items-center gap-1.5 text-sm text-slate-700">
                      <GraduationCap className="h-4 w-4" aria-hidden /> {course.enrolled_count ?? 0} students · Manage course →
                    </p>
                  </Card>
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </>
  )
}
