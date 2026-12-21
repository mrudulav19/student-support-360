import { useState } from 'react'
import { Link } from 'react-router'
import { AlertTriangle, BookOpenCheck, CalendarCheck, ClipboardX, Gauge, TrendingUp, Users } from 'lucide-react'
import { Table, Td } from '../../components/data'
import { CategoryBadge } from '../warnings/parts'
import { Alert, Card, EmptyState, Spinner } from '../../components/ui'
import { formatDate, formatPercent } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import type { StudentPerformance, TeachingDashboardData } from '../../types'
import {
  ActivityList,
  AttendanceTrendChart,
  FilterBar,
  MetricTile,
  PercentBarChart,
  PerformanceBadge,
  ProgressChart,
} from './components'
import { percentTone, useAnalyticsFilters } from './helpers'

function PercentCell({ value }: { value: number | null }) {
  if (value === null) return <span className="text-slate-400">—</span>
  const tone = value >= 75 ? 'text-emerald-700' : value >= 50 ? 'text-amber-700' : 'text-rose-700'
  return <span className={`font-medium ${tone}`}>{value.toFixed(1)}%</span>
}

function StudentRow({ s }: { s: StudentPerformance }) {
  return (
    <tr>
      <Td>
        <Link to={`/students/${s.student_id}/dashboard`} className="font-medium text-indigo-700 hover:underline">
          {s.full_name}
        </Link>
        <p className="text-xs text-slate-500">
          {s.student_code} · {s.course_codes}
        </p>
      </Td>
      <Td>
        <PercentCell value={s.attendance_percentage} />
      </Td>
      <Td>
        <PercentCell value={s.assignment_average} />
      </Td>
      <Td>
        <PercentCell value={s.exam_average} />
      </Td>
      <Td>
        <span className={s.missing_assignments >= 2 ? 'font-medium text-rose-700' : ''}>{s.missing_assignments}</span>
      </Td>
      <Td>
        <div className="flex flex-col items-start gap-1">
          <span className="text-sm text-slate-900">{formatPercent(s.overall_performance)}</span>
          <PerformanceBadge band={s.performance_band} />
        </div>
      </Td>
    </tr>
  )
}

/** Class-level dashboard: a teacher's own courses, or every course for an administrator. */
export function TeachingAnalytics({ scope }: { scope: 'teacher' | 'admin' }) {
  const { termId, courseId, qs, update } = useAnalyticsFilters()
  const { data, error, loading } = useApi<TeachingDashboardData>(`/api/analytics/teaching${qs}`)
  const [showAll, setShowAll] = useState(false)
  const st = data?.stats
  const attention =
    data?.students.filter((s) => s.warning_category === 'needs_attention' || s.warning_category === 'support_recommended') ?? []

  return (
    <>
      <FilterBar filters={data?.filters} termId={termId} courseId={courseId} onChange={update} />
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner label="Loading dashboard" />}
      {data && st && (
        <div className={loading ? 'opacity-60 transition-opacity' : ''}>
          <div className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-3">
            <MetricTile
              label={scope === 'teacher' ? 'Assigned students' : 'Students'}
              value={st.total_students}
              hint="Active enrollments in the selected courses"
              icon={Users}
            />
            <MetricTile
              label="Average assignment performance"
              value={formatPercent(st.assignment_average)}
              hint={`Submission rate ${formatPercent(st.submission_rate)}`}
              icon={TrendingUp}
              tone={percentTone(st.assignment_average)}
            />
            <MetricTile
              label="Average attendance"
              value={formatPercent(st.attendance_average)}
              icon={CalendarCheck}
              tone={percentTone(st.attendance_average)}
            />
            <MetricTile
              label="Average examination score"
              value={formatPercent(st.exam_average)}
              icon={BookOpenCheck}
              tone={percentTone(st.exam_average)}
            />
            <MetricTile
              label="Missing assignments"
              value={st.missing_assignments}
              hint={`${st.students_with_missing} student${st.students_with_missing === 1 ? '' : 's'} · ${st.late_submissions} late submissions`}
              icon={ClipboardX}
              tone={st.missing_assignments === 0 ? 'good' : 'critical'}
            />
            <MetricTile
              label="Students requiring attention"
              value={st.students_requiring_attention}
              hint={`Overall class average ${formatPercent(st.overall_average)}`}
              icon={st.students_requiring_attention ? AlertTriangle : Gauge}
              tone={st.students_requiring_attention ? 'warning' : 'good'}
            />
          </div>

          <Card className="mb-6">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-slate-900">Students requiring attention</h2>
                <p className="text-xs text-slate-500">
                  Students the early-warning engine rates Needs Attention or Support Recommended.{' '}
                  <Link to="/warnings" className="font-medium text-indigo-600 hover:text-indigo-700">
                    Open early warnings →
                  </Link>
                </p>
              </div>
              {data.students.length > 0 && (
                <button
                  type="button"
                  onClick={() => setShowAll((v) => !v)}
                  className="rounded-md px-2 py-1 text-sm font-medium text-indigo-600 hover:bg-indigo-50"
                >
                  {showAll ? 'Show only students requiring attention' : `Show all ${data.students.length} students`}
                </button>
              )}
            </div>
            {!showAll && attention.length === 0 ? (
              <EmptyState
                icon={Gauge}
                title={data.students.length ? 'No students need attention right now' : 'No students in the selected courses'}
              />
            ) : !showAll ? (
              <ul className="divide-y divide-slate-100">
                {attention.map((s) => (
                  <li key={s.student_id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <Link to={`/warnings/students/${s.student_id}`} className="font-medium text-indigo-700 hover:underline">
                        {s.full_name}
                      </Link>
                      {s.warning_category && (
                        <span className="ml-2 align-middle">
                          <CategoryBadge category={s.warning_category} />
                        </span>
                      )}
                      <span className="ml-2 text-xs text-slate-500">
                        {s.student_code} · {s.course_codes}
                      </span>
                      <ul className="mt-1 flex flex-wrap gap-1.5">
                        {s.reasons.map((r) => (
                          <li
                            key={r}
                            className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-900 ring-1 ring-inset ring-amber-600/20"
                          >
                            <AlertTriangle className="h-3 w-3" aria-hidden /> {r}
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="shrink-0 sm:text-right">
                      <p className="text-sm text-slate-900">{formatPercent(s.overall_performance)}</p>
                      <PerformanceBadge band={s.performance_band} />
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <Table head={['Student', 'Attendance', 'Assignments', 'Exams', 'Missing', 'Overall']}>
                {data.students.map((s) => (
                  <StudentRow key={s.student_id} s={s} />
                ))}
              </Table>
            )}
          </Card>

          <div className="mb-6 grid gap-4 lg:grid-cols-2">
            <PercentBarChart
              title="Assignment performance"
              description="Class average mark on each assignment"
              valueName="Class average"
              emptyText="Assignments appear here once their deadline passes or they are marked."
              data={data.assignment_chart.map((a) => ({
                key: a.assignment_id,
                label: a.title,
                value: a.average,
                detail: `${a.course_code} · ${formatPercent(a.submission_rate)} submitted`,
                note: a.average === null ? 'Not marked yet' : undefined,
              }))}
              extraColumns={[{ head: 'Subject · submitted', cell: (d) => d.detail }]}
            />
            <AttendanceTrendChart data={data.attendance_trend} description="Class attendance each week (leave not counted)" />
            <PercentBarChart
              title="Examination performance"
              description="Class average on each examination"
              valueName="Class average"
              emptyText="Examination results appear here once they are entered."
              data={data.exam_chart.map((e) => ({
                key: e.exam_id,
                label: `${e.course_code} ${e.name}`,
                value: e.average,
                detail: `${e.course_code} · range ${formatPercent(e.lowest)}–${formatPercent(e.highest)} · ${e.results_entered}/${e.expected} entered`,
              }))}
              extraColumns={[{ head: 'Subject · range · entered', cell: (d) => d.detail }]}
            />
            <ProgressChart data={data.progress} description="Class running averages at the end of each week" />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="mb-3 font-semibold text-slate-900">Missing assignments</h2>
              {data.missing_by_assignment.length === 0 ? (
                <EmptyState icon={ClipboardX} title="No past deadlines yet" />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data.missing_by_assignment.map((m) => (
                    <li key={m.assignment_id} className="flex items-center justify-between gap-3 py-2.5">
                      <div className="min-w-0">
                        <Link
                          to={`/assignments/${m.assignment_id}`}
                          className="truncate text-sm font-medium text-slate-900 hover:underline"
                        >
                          {m.title}
                        </Link>
                        <p className="text-xs text-slate-500">
                          {m.course_code} · due {formatDate(m.due_at)}
                        </p>
                      </div>
                      <span className={`text-sm font-medium ${m.missing ? 'text-rose-700' : 'text-emerald-700'}`}>
                        {m.missing} of {m.expected} missing
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <ActivityList items={data.recent_activity} />
          </div>
        </div>
      )}
    </>
  )
}
