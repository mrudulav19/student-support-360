import { Link, useSearchParams } from 'react-router'
import { AlertOctagon, AlertTriangle, CheckCircle2, ShieldAlert, SlidersHorizontal, type LucideIcon } from 'lucide-react'
import { Alert, Card, EmptyState, PageHeader, Spinner } from '../../components/ui'
import { formatDate, formatPercent } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import type { WarningCategory, WarningList } from '../../types'
import { CATEGORY_LABELS, STATUS_LABELS } from './labels'
import { CategoryBadge, Disclaimer, IndicatorList } from './parts'

const TILES: { category: WarningCategory; icon: LucideIcon; tone: string }[] = [
  { category: 'support_recommended', icon: AlertOctagon, tone: 'border-l-rose-500 text-rose-700' },
  { category: 'needs_attention', icon: AlertTriangle, tone: 'border-l-amber-400 text-amber-700' },
  { category: 'on_track', icon: CheckCircle2, tone: 'border-l-emerald-500 text-emerald-700' },
]

export function WarningsPage() {
  const [params, setParams] = useSearchParams()
  const category = (params.get('category') ?? '') as WarningCategory | ''
  const courseId = params.get('course') ?? ''
  const query = new URLSearchParams()
  if (category) query.set('category', category)
  if (courseId) query.set('course_id', courseId)
  const qs = query.toString()
  const { data, error, loading } = useApi<WarningList>(`/api/warnings${qs ? `?${qs}` : ''}`)

  function set(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  return (
    <>
      <PageHeader
        title="Early warnings"
        description="Students who may need academic support, with the exact reasons"
        actions={
          <Link to="/warnings/settings" className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:text-indigo-700">
            <SlidersHorizontal className="h-4 w-4" aria-hidden /> Thresholds and rules
          </Link>
        }
      />
      <div className="mb-4">
        <Disclaimer />
      </div>

      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        {TILES.map(({ category: c, icon: Icon, tone }) => {
          const active = category === c
          return (
            <button
              key={c}
              type="button"
              onClick={() => set('category', active ? '' : c)}
              aria-pressed={active}
              className={`flex items-center gap-3 rounded-xl border border-l-4 bg-white p-4 text-left shadow-sm transition hover:shadow ${tone} ${
                active ? 'border-indigo-400 ring-2 ring-indigo-500/30' : 'border-slate-200'
              }`}
            >
              <Icon className="h-6 w-6 shrink-0" aria-hidden />
              <span>
                <span className="block text-sm text-slate-600">{CATEGORY_LABELS[c]}</span>
                <span className="block text-2xl font-semibold text-slate-900">{data?.counts[c] ?? '—'}</span>
              </span>
            </button>
          )
        })}
      </div>

      <div className="mb-6 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Category
          <select
            aria-label="Filter by warning category"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            value={category}
            onChange={(e) => set('category', e.target.value)}
          >
            <option value="">All categories</option>
            {(Object.keys(CATEGORY_LABELS) as WarningCategory[]).map((c) => (
              <option key={c} value={c}>
                {CATEGORY_LABELS[c]}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Course
          <select
            aria-label="Filter by course"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            value={courseId}
            onChange={(e) => set('course', e.target.value)}
          >
            <option value="">All my courses</option>
            {data?.filters.courses.map((c) => (
              <option key={c.id} value={c.id}>
                {c.code} · {c.title}
              </option>
            ))}
          </select>
        </label>
      </div>

      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner label="Evaluating students" />}
      {data && data.students.length === 0 && (
        <Card>
          <EmptyState
            icon={ShieldAlert}
            title={category ? `No students are ${CATEGORY_LABELS[category]}` : 'No students to show'}
            description={category ? 'Try another category.' : 'Students appear here once they are enrolled in your courses.'}
          />
        </Card>
      )}
      {data && data.students.length > 0 && (
        <ul className={`space-y-3 ${loading ? 'opacity-60' : ''}`}>
          {data.students.map((s) => (
            <li key={s.student_id}>
              <Card>
                <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link to={`/warnings/students/${s.student_id}`} className="font-semibold text-indigo-700 hover:underline">
                        {s.full_name}
                      </Link>
                      <CategoryBadge category={s.category} />
                      <span className="text-xs text-slate-500">
                        {s.student_code} · {s.course_codes} · score {s.score}
                      </span>
                    </div>
                    <div className="mt-2">
                      <IndicatorList indicators={s.indicators} compact />
                    </div>
                  </div>
                  <dl className="grid shrink-0 grid-cols-3 gap-3 text-xs md:w-72">
                    <div>
                      <dt className="text-slate-500">Attendance</dt>
                      <dd className="font-medium text-slate-900">{formatPercent(s.metrics.attendance_percentage)}</dd>
                    </div>
                    <div>
                      <dt className="text-slate-500">Assignments</dt>
                      <dd className="font-medium text-slate-900">{formatPercent(s.metrics.assignment_average)}</dd>
                    </div>
                    <div>
                      <dt className="text-slate-500">Exams</dt>
                      <dd className="font-medium text-slate-900">{formatPercent(s.metrics.exam_average)}</dd>
                    </div>
                    <div className="col-span-3 text-slate-600">
                      {s.category !== 'on_track' &&
                        (s.acknowledged_at ? `Acknowledged ${formatDate(s.acknowledged_at)}` : 'Not yet acknowledged')}
                      {s.interventions.open_count > 0 &&
                        ` · ${s.interventions.open_count} open intervention${s.interventions.open_count === 1 ? '' : 's'}` +
                          (s.interventions.latest_status ? ` (${STATUS_LABELS[s.interventions.latest_status]})` : '')}
                      {s.interventions.next_follow_up && ` · follow-up ${formatDate(s.interventions.next_follow_up)}`}
                    </div>
                  </dl>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
