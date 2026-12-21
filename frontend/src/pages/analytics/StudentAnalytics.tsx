import { Link } from 'react-router'
import {
  BookOpenCheck,
  CalendarCheck,
  CalendarClock,
  ClipboardCheck,
  ClipboardList,
  ClipboardX,
  Clock,
  Gauge,
  TrendingUp,
} from 'lucide-react'
import { StatusBadge } from '../../components/data'
import { Alert, Card, EmptyState, Spinner } from '../../components/ui'
import { formatDateTime, formatPercent } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import type { StudentDashboardData } from '../../types'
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

/** A student's academic dashboard. `endpoint` is /api/analytics/me or /api/analytics/students/{id}. */
export function StudentAnalytics({ endpoint, self }: { endpoint: string; self: boolean }) {
  const { termId, courseId, qs, update } = useAnalyticsFilters()
  const { data, error, loading } = useApi<StudentDashboardData>(`${endpoint}${qs}`)
  const s = data?.summary
  const missingTone = !s ? 'neutral' : s.missing_assignments === 0 ? 'good' : s.missing_assignments === 1 ? 'warning' : 'critical'

  return (
    <>
      <FilterBar filters={data?.filters} termId={termId} courseId={courseId} onChange={update} />
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner label="Loading dashboard" />}
      {data && s && (
        <div className={loading ? 'opacity-60 transition-opacity' : ''}>
          <Card className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-4">
              <div className="rounded-xl bg-indigo-50 p-3 text-indigo-600">
                <Gauge className="h-7 w-7" aria-hidden />
              </div>
              <div>
                <p className="text-sm text-slate-500">Overall academic performance</p>
                <p className="text-3xl font-semibold text-slate-900">{formatPercent(data.overall_performance)}</p>
              </div>
            </div>
            <div className="flex flex-col items-start gap-1 sm:items-end">
              <PerformanceBadge band={data.performance_band} />
              <p className="text-xs text-slate-500">40% assignments · 40% examinations · 20% attendance</p>
            </div>
          </Card>

          <div className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <MetricTile label="Total assignments" value={s.total_assignments} icon={ClipboardList} />
            <MetricTile
              label="Submitted"
              value={s.submitted_assignments}
              hint={`of ${s.total_assignments} assignments`}
              icon={ClipboardCheck}
            />
            <MetricTile
              label="Missing"
              value={s.missing_assignments}
              hint="Past the deadline, not submitted"
              icon={ClipboardX}
              tone={missingTone}
            />
            <MetricTile
              label="Late submissions"
              value={s.late_submissions}
              icon={Clock}
              tone={s.late_submissions === 0 ? 'good' : s.late_submissions === 1 ? 'warning' : 'critical'}
            />
            <MetricTile
              label="Assignment average"
              value={formatPercent(s.assignment_average)}
              icon={TrendingUp}
              tone={percentTone(s.assignment_average)}
            />
            <MetricTile
              label="Attendance"
              value={formatPercent(s.attendance_percentage)}
              hint={`${s.present} present · ${s.absent} absent · ${s.leave} leave`}
              icon={CalendarCheck}
              tone={percentTone(s.attendance_percentage)}
            />
            <MetricTile
              label="Examination average"
              value={formatPercent(s.exam_average)}
              hint={`${s.exams_taken} result${s.exams_taken === 1 ? '' : 's'}`}
              icon={BookOpenCheck}
              tone={percentTone(s.exam_average)}
            />
            <MetricTile label="Upcoming deadlines" value={data.upcoming.length} icon={CalendarClock} />
          </div>

          <div className="mb-6 grid gap-4 lg:grid-cols-2">
            <PercentBarChart
              title="Assignment performance"
              description="Your mark on each assignment"
              valueName="Score"
              emptyText="Assignments appear here once their deadline passes or they are marked."
              data={data.assignment_chart.map((a) => ({
                key: a.assignment_id,
                label: a.title,
                value: a.percentage,
                detail: `${a.course_code} · ${a.status.replace('_', ' ')}`,
                note: a.status === 'missing' ? 'Missing' : a.percentage === null ? 'Not marked yet' : undefined,
              }))}
              extraColumns={[{ head: 'Status', cell: (d) => d.detail?.split(' · ')[1] }]}
            />
            <AttendanceTrendChart
              data={data.attendance_trend}
              description="Weekly attendance (present ÷ present + absent; leave not counted)"
            />
            <PercentBarChart
              title="Examination performance"
              description="Your score on each examination"
              valueName="Score"
              emptyText="Examination results appear here once they are entered."
              data={data.exam_chart.map((e) => ({
                key: e.exam_id,
                label: `${e.course_code} ${e.name}`,
                value: e.percentage,
                detail: e.course_code,
              }))}
              extraColumns={[{ head: 'Subject', cell: (d) => d.detail }]}
            />
            <ProgressChart data={data.progress} description="Running averages at the end of each week" />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="mb-3 font-semibold text-slate-900">Upcoming deadlines</h2>
              {data.upcoming.length === 0 ? (
                <EmptyState icon={CalendarClock} title="No upcoming deadlines" description="New assignments will show up here." />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data.upcoming.map((u) => (
                    <li key={u.assignment_id} className="flex items-center justify-between gap-3 py-2.5">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-900">{u.title}</p>
                        <p className="text-xs text-slate-500">
                          {u.course_code} · due {formatDateTime(u.due_at)} · {u.max_marks} marks
                        </p>
                      </div>
                      <StatusBadge status={u.status} />
                    </li>
                  ))}
                </ul>
              )}
              {self && (
                <Link
                  to="/my/assignments"
                  className="mt-3 inline-block text-sm font-medium text-indigo-600 hover:text-indigo-700"
                >
                  All my assignments →
                </Link>
              )}
            </Card>
            <ActivityList items={data.recent_activity} />
          </div>
        </div>
      )}
    </>
  )
}
