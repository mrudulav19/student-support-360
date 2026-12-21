import { useState, type ReactNode } from 'react'
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  CircleAlert,
  ClipboardCheck,
  ClipboardX,
  Clock,
  FileText,
  Table2,
  UserX,
  type LucideIcon,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Card, EmptyState } from '../../components/ui'
import { formatDate, formatPercent } from '../../lib/format'
import { ATTENDANCE_THRESHOLD, SERIES, weekLabel } from './helpers'
import type { ActivityItem, AnalyticsFilters, AttendancePoint, PerformanceBand, ProgressPoint } from '../../types'

const AXIS = '#64748b' // slate-500: recessive axes and grid
const GRID = '#e2e8f0' // slate-200
const THRESHOLD = '#94a3b8' // slate-400

function truncate(text: string, max = 14): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text
}

// ------------------------------------------------------------------ filters

export function FilterBar({
  filters,
  termId,
  courseId,
  onChange,
}: {
  filters: AnalyticsFilters | undefined
  termId: string
  courseId: string
  onChange: (next: { term?: string; course?: string }) => void
}) {
  const courses = (filters?.courses ?? []).filter((c) => !termId || c.term_id === termId)
  const selectClass =
    'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30'
  return (
    <div className="mb-6 flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
        Semester
        <select
          className={selectClass}
          value={termId}
          onChange={(e) => onChange({ term: e.target.value, course: '' })}
          aria-label="Filter by semester"
        >
          <option value="">All semesters</option>
          {filters?.terms.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
        Subject
        <select
          className={selectClass}
          value={courseId}
          onChange={(e) => onChange({ course: e.target.value })}
          aria-label="Filter by subject"
        >
          <option value="">All subjects</option>
          {courses.map((c) => (
            <option key={c.id} value={c.id}>
              {c.code} · {c.title}
            </option>
          ))}
        </select>
      </label>
      {(termId || courseId) && (
        <button
          type="button"
          onClick={() => onChange({ term: '', course: '' })}
          className="rounded-lg px-3 py-2 text-sm font-medium text-indigo-600 hover:bg-indigo-50"
        >
          Clear filters
        </button>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ indicators
const BANDS: Record<PerformanceBand, { label: string; icon: LucideIcon; className: string }> = {
  good: { label: 'Good', icon: CheckCircle2, className: 'bg-emerald-50 text-emerald-800 ring-emerald-600/20' },
  satisfactory: { label: 'Satisfactory', icon: AlertTriangle, className: 'bg-amber-50 text-amber-800 ring-amber-600/20' },
  needs_improvement: { label: 'Needs improvement', icon: CircleAlert, className: 'bg-rose-50 text-rose-800 ring-rose-600/20' },
}

export function PerformanceBadge({ band }: { band: PerformanceBand | null }) {
  if (!band) return <span className="text-sm text-slate-400">No data yet</span>
  const { label, icon: Icon, className } = BANDS[band]
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden /> {label}
    </span>
  )
}

/** A metric tile with a status colour on the value (always paired with the % text). */
export function MetricTile({
  label,
  value,
  hint,
  icon: Icon,
  tone = 'neutral',
}: {
  label: string
  value: ReactNode
  hint?: ReactNode
  icon: LucideIcon
  tone?: 'neutral' | 'good' | 'warning' | 'critical'
}) {
  const toneClass = {
    neutral: 'bg-indigo-50 text-indigo-600',
    good: 'bg-emerald-50 text-emerald-700',
    warning: 'bg-amber-50 text-amber-700',
    critical: 'bg-rose-50 text-rose-700',
  }[tone]
  const edge = {
    neutral: '',
    good: 'border-l-4 border-l-emerald-500',
    warning: 'border-l-4 border-l-amber-400',
    critical: 'border-l-4 border-l-rose-500',
  }[tone]
  return (
    <Card className={`flex items-start gap-3 ${edge}`}>
      <div className={`hidden rounded-lg p-2 sm:block ${toneClass}`}>
        <Icon className="h-5 w-5" aria-hidden />
      </div>
      <div className="min-w-0">
        <p className="text-sm text-slate-500">{label}</p>
        <p className="text-2xl font-semibold text-slate-900">{value}</p>
        {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
      </div>
    </Card>
  )
}

// ------------------------------------------------------------------ chart frame
interface TableSpec {
  head: string[]
  rows: ReactNode[][]
}

export function ChartCard({
  title,
  description,
  isEmpty,
  emptyText,
  table,
  height = 256,
  children,
}: {
  title: string
  description?: string
  isEmpty: boolean
  emptyText: string
  table: TableSpec
  height?: number
  children: ReactNode
}) {
  const [showTable, setShowTable] = useState(false)
  return (
    <Card className="flex flex-col">
      <section aria-label={title} className="flex flex-col">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            <h2 className="font-semibold text-slate-900">{title}</h2>
            {description && <p className="text-xs text-slate-500">{description}</p>}
          </div>
          {!isEmpty && (
            <button
              type="button"
              onClick={() => setShowTable((v) => !v)}
              className="inline-flex shrink-0 items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
              aria-pressed={showTable}
            >
              {showTable ? <BarChart3 className="h-3.5 w-3.5" aria-hidden /> : <Table2 className="h-3.5 w-3.5" aria-hidden />}
              {showTable ? 'Show chart' : 'Show table'}
            </button>
          )}
        </div>
        {isEmpty ? (
          <EmptyState icon={BarChart3} title="No data yet" description={emptyText} />
        ) : showTable ? (
          <div className="max-h-64 overflow-auto">
            <table className="min-w-full text-sm" aria-label={`${title} data`}>
              <thead className="sticky top-0 bg-white text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  {table.head.map((h) => (
                    <th key={h} className="px-2 py-1.5 font-medium">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {table.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((cell, j) => (
                      <td key={j} className="px-2 py-1.5 text-slate-700">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="w-full" style={{ height }}>
            <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 400, height }}>
              {children as React.ReactElement}
            </ResponsiveContainer>
          </div>
        )}
      </section>
    </Card>
  )
}

const axisProps = { stroke: AXIS, tick: { fill: AXIS, fontSize: 12 }, tickLine: false, axisLine: { stroke: GRID } }
const percentAxis = { ...axisProps, domain: [0, 100] as [number, number], ticks: [0, 25, 50, 75, 100], unit: '%', width: 48 }
const tooltipStyle = {
  contentStyle: { borderRadius: 8, border: '1px solid #e2e8f0', fontSize: 12, boxShadow: '0 4px 12px rgb(15 23 42 / 0.08)' },
  labelStyle: { color: '#0f172a', fontWeight: 600 },
  itemStyle: { color: '#334155' },
}
const pct = (value: unknown) => (typeof value === 'number' ? `${value.toFixed(1)}%` : '—')

// ------------------------------------------------------------------ charts
export interface BarDatum {
  key: string
  label: string
  value: number | null
  detail?: string
  /** Shown in place of a bar when there is no value, e.g. "Missing". */
  note?: string
}

/** One-series bar chart of percentages (assignment or exam performance). */
export function PercentBarChart({
  title,
  description,
  data,
  valueName,
  emptyText,
  extraColumns,
}: {
  title: string
  description: string
  data: BarDatum[]
  valueName: string
  emptyText: string
  extraColumns?: { head: string; cell: (d: BarDatum) => ReactNode }[]
}) {
  const plotted = data.filter((d) => d.value !== null)
  return (
    <ChartCard
      title={title}
      description={description}
      isEmpty={data.length === 0}
      emptyText={emptyText}
      height={Math.max(160, data.length * 30 + 40)}
      table={{
        head: ['Item', valueName, ...(extraColumns?.map((c) => c.head) ?? [])],
        rows: data.map((d) => [d.label, formatPercent(d.value), ...(extraColumns?.map((c) => c.cell(d)) ?? [])]),
      }}
    >
      {plotted.length === 0 ? (
        <div className="flex h-full items-center justify-center text-sm text-slate-500">Nothing has been marked yet.</div>
      ) : (
        <BarChart
          data={data.map((d) => ({ ...d, stub: d.value === null ? 0.5 : null }))}
          layout="vertical"
          margin={{ top: 4, right: 16, bottom: 0, left: 0 }}
          barCategoryGap="25%"
        >
          <CartesianGrid horizontal={false} stroke={GRID} />
          <XAxis type="number" {...percentAxis} />
          <YAxis
            type="category"
            dataKey="label"
            {...axisProps}
            width={136}
            interval={0}
            tickFormatter={(v: string) => truncate(v, 20)}
          />
          <Tooltip
            {...tooltipStyle}
            cursor={{ fill: '#f1f5f9' }}
            formatter={(value) => [pct(value), valueName]}
            labelFormatter={(label, payload) => {
              const detail = (payload?.[0]?.payload as BarDatum | undefined)?.detail
              return detail ? `${label} · ${detail}` : String(label)
            }}
          />
          <Bar dataKey="value" name={valueName} stackId="one" fill={SERIES.overall} radius={[0, 4, 4, 0]} maxBarSize={22} />
          <Bar dataKey="stub" stackId="one" fill="transparent" isAnimationActive={false} legendType="none" tooltipType="none">
            <LabelList dataKey="note" position="right" fill="#64748b" fontSize={11} />
          </Bar>
        </BarChart>
      )}
    </ChartCard>
  )
}

export function AttendanceTrendChart({ data, description }: { data: AttendancePoint[]; description: string }) {
  return (
    <ChartCard
      title="Attendance trend"
      description={`${description}. Dashed line: ${ATTENDANCE_THRESHOLD}% target.`}
      isEmpty={data.length === 0}
      emptyText="Attendance appears here once it has been recorded."
      table={{
        head: ['Week of', 'Present', 'Absent', 'Leave', 'Attendance'],
        rows: data.map((d) => [weekLabel(d.week_start), d.present, d.absent, d.leave, formatPercent(d.percentage)]),
      }}
    >
      <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="week_start" {...axisProps} tickFormatter={weekLabel} />
        <YAxis {...percentAxis} />
        <ReferenceLine y={ATTENDANCE_THRESHOLD} stroke={THRESHOLD} strokeDasharray="4 4" />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(label) => `Week of ${weekLabel(String(label))}`}
          formatter={(value, _name, item) => {
            const p = item.payload as AttendancePoint
            return [`${pct(value)} (${p.present} present, ${p.absent} absent, ${p.leave} leave)`, 'Attendance']
          }}
        />
        <Line
          type="monotone"
          dataKey="percentage"
          name="Attendance"
          stroke={SERIES.overall}
          strokeWidth={2}
          dot={{ r: 4, strokeWidth: 2, fill: '#fff' }}
          activeDot={{ r: 6 }}
          connectNulls
        />
      </LineChart>
    </ChartCard>
  )
}

const PROGRESS_SERIES = [
  { key: 'overall', name: 'Overall', color: SERIES.overall, width: 3 },
  { key: 'assignment_average', name: 'Assignments', color: SERIES.assignments, width: 2 },
  { key: 'exam_average', name: 'Examinations', color: SERIES.exams, width: 2 },
  { key: 'attendance_percentage', name: 'Attendance', color: SERIES.attendance, width: 2 },
] as const

export function ProgressChart({ data, description }: { data: ProgressPoint[]; description: string }) {
  return (
    <ChartCard
      title="Overall academic progress"
      description={description}
      isEmpty={data.length === 0}
      emptyText="Progress appears once marks or attendance have been recorded."
      table={{
        head: ['Week of', 'Overall', 'Assignments', 'Examinations', 'Attendance'],
        rows: data.map((d) => [
          weekLabel(d.week_start),
          formatPercent(d.overall),
          formatPercent(d.assignment_average),
          formatPercent(d.exam_average),
          formatPercent(d.attendance_percentage),
        ]),
      }}
    >
      <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="week_start" {...axisProps} tickFormatter={weekLabel} />
        <YAxis {...percentAxis} />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(label) => `Up to week of ${weekLabel(String(label))}`}
          formatter={(v) => pct(v)}
        />
        <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, color: '#334155' }} />
        {PROGRESS_SERIES.map((s) => (
          <Line
            key={s.key}
            type="monotone"
            dataKey={s.key}
            name={s.name}
            stroke={s.color}
            strokeWidth={s.width}
            dot={{ r: 3, strokeWidth: 2, fill: '#fff' }}
            activeDot={{ r: 5 }}
            connectNulls
          />
        ))}
      </LineChart>
    </ChartCard>
  )
}

// ------------------------------------------------------------------ activity
const ACTIVITY: Record<ActivityItem['kind'], { icon: LucideIcon; className: string; label: string }> = {
  graded: { icon: ClipboardCheck, className: 'text-emerald-700 bg-emerald-50', label: 'Graded' },
  submitted: { icon: FileText, className: 'text-indigo-700 bg-indigo-50', label: 'Submitted' },
  late: { icon: Clock, className: 'text-amber-700 bg-amber-50', label: 'Late' },
  missing: { icon: ClipboardX, className: 'text-rose-700 bg-rose-50', label: 'Missing' },
  exam: { icon: CheckCircle2, className: 'text-sky-700 bg-sky-50', label: 'Exam result' },
  absent: { icon: UserX, className: 'text-rose-700 bg-rose-50', label: 'Absent' },
}

export function ActivityList({ items }: { items: ActivityItem[] }) {
  return (
    <Card>
      <h2 className="mb-3 font-semibold text-slate-900">Recent academic activity</h2>
      {items.length === 0 ? (
        <EmptyState icon={Clock} title="No activity yet" description="Grades, exam results and attendance will show up here." />
      ) : (
        <ul className="divide-y divide-slate-100">
          {items.map((item, i) => {
            const { icon: Icon, className, label } = ACTIVITY[item.kind]
            return (
              <li key={i} className="flex items-start gap-3 py-2.5">
                <span className={`mt-0.5 rounded-md p-1.5 ${className}`} title={label}>
                  <Icon className="h-4 w-4" aria-hidden />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-slate-900">{item.text}</p>
                  <p className="text-xs text-slate-500">
                    <span className="sr-only">{label}. </span>
                    {item.course_code} · {formatDate(item.date)}
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </Card>
  )
}
