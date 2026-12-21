import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { ArrowLeft, BarChart3, CheckCheck, History, Lightbulb, Plus, UserRound } from 'lucide-react'
import { Alert, Button, Card, EmptyState, Spinner } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDate, formatDateTime, formatPercent } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import type { Intervention, StudentWarningDetail } from '../../types'
import { CATEGORY_LABELS } from './labels'
import { CategoryBadge, Disclaimer, IndicatorList, InterventionCard, NewInterventionModal } from './parts'

export function StudentWarningPage() {
  const { studentId = '' } = useParams()
  const id = encodeURIComponent(studentId)
  const { data, error, loading, setData } = useApi<StudentWarningDetail>(`/api/warnings/students/${id}`)
  const ack = useAction()
  const [creating, setCreating] = useState(false)

  if (loading && !data) return <Spinner label="Evaluating" />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data) return null

  async function acknowledge() {
    const updated = await ack.run(() => apiFetch<StudentWarningDetail>(`/api/warnings/students/${id}/acknowledge`, { method: 'POST' }))
    if (updated) setData(updated)
  }

  function replaceIntervention(next: Intervention) {
    setData((d) => d && { ...d, interventions: d.interventions.map((i) => (i.id === next.id ? next : i)) })
  }

  const m = data.metrics
  const s = data.settings

  return (
    <>
      <Link to="/warnings" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Early warnings
      </Link>

      <Card className="mb-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="font-mono text-xs text-slate-500">{data.student_code}</p>
            <h1 className="text-2xl font-semibold tracking-tight">{data.full_name}</h1>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <CategoryBadge category={data.category} size="lg" />
              <span className="text-sm text-slate-600">
                Score {data.score} · Needs Attention from {s.needs_attention_score}, Support Recommended from {s.support_recommended_score}{' '}
                across {s.support_min_areas}+ areas
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Evaluated {formatDateTime(data.evaluated_at)} · last changed {formatDateTime(data.changed_at)}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to={`/students/${id}/dashboard`}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
            >
              <BarChart3 className="h-4 w-4" aria-hidden /> Dashboard
            </Link>
            <Link
              to={`/students/${id}`}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
            >
              <UserRound className="h-4 w-4" aria-hidden /> Profile
            </Link>
          </div>
        </div>
        <div className="mt-4">
          <Disclaimer />
        </div>
      </Card>

      <div className="mb-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <h2 className="mb-3 font-semibold text-slate-900">Why this warning</h2>
          <IndicatorList indicators={data.indicators} />
          <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs text-slate-500">Attendance</dt>
              <dd className="font-medium">{formatPercent(m.attendance_percentage)}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Assignment average</dt>
              <dd className="font-medium">{formatPercent(m.assignment_average)}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Missing assignments</dt>
              <dd className="font-medium">{m.missing_assignments}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Exam average</dt>
              <dd className="font-medium">{formatPercent(m.exam_average)}</dd>
            </div>
          </dl>
        </Card>
        <Card>
          <h2 className="mb-3 flex items-center gap-2 font-semibold text-slate-900">
            <Lightbulb className="h-4 w-4 text-amber-500" aria-hidden /> Suggested action
          </h2>
          <ul className="space-y-2 text-sm text-slate-800">
            {data.suggested_actions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
          {data.category !== 'on_track' && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              {data.acknowledged_at ? (
                <p className="flex items-center gap-2 text-sm text-emerald-700">
                  <CheckCheck className="h-4 w-4" aria-hidden /> Acknowledged by {data.acknowledged_by_name ?? 'staff'} on{' '}
                  {formatDate(data.acknowledged_at)}
                </p>
              ) : (
                <Button onClick={() => void acknowledge()} loading={ack.busy}>
                  <CheckCheck className="h-4 w-4" aria-hidden /> Acknowledge warning
                </Button>
              )}
              {ack.error && <p className="mt-2 text-sm text-rose-700">{ack.error}</p>}
            </div>
          )}
        </Card>
      </div>

      <Card className="mb-6">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold text-slate-900">Interventions</h2>
          <Button variant="secondary" onClick={() => setCreating(true)}>
            <Plus className="h-4 w-4" aria-hidden /> Record intervention
          </Button>
        </div>
        {data.interventions.length === 0 ? (
          <EmptyState icon={Lightbulb} title="No interventions yet" description="Record a conversation, a plan or a follow-up here." />
        ) : (
          <div className="space-y-3">
            {data.interventions.map((i) => (
              <InterventionCard key={i.id} intervention={i} onChange={replaceIntervention} />
            ))}
          </div>
        )}
      </Card>

      <Card>
        <h2 className="mb-3 flex items-center gap-2 font-semibold text-slate-900">
          <History className="h-4 w-4" aria-hidden /> Warning history
        </h2>
        <ol className="space-y-3">
          {data.history.map((h) => (
            <li key={h.id} className="border-l-2 border-slate-200 pl-3">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <CategoryBadge category={h.category} />
                <span className="text-slate-600">
                  {h.previous_category ? `from ${CATEGORY_LABELS[h.previous_category]} · ` : 'first evaluation · '}score {h.score} ·{' '}
                  {formatDateTime(h.created_at)}
                </span>
                {h.acknowledged_at && <span className="text-xs text-emerald-700">acknowledged by {h.acknowledged_by_name ?? 'staff'}</span>}
              </div>
              {h.indicators.length > 0 && (
                <ul className="mt-1 list-disc pl-5 text-xs text-slate-600">
                  {h.indicators.map((i) => (
                    <li key={i.code}>{i.reason}</li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ol>
      </Card>

      <NewInterventionModal
        studentId={id}
        open={creating}
        onClose={() => setCreating(false)}
        suggestedTitle={data.category === 'support_recommended' ? 'Supportive conversation with the student' : 'Check-in with the student'}
        onSaved={(i) => {
          setCreating(false)
          setData((d) => d && { ...d, interventions: [i, ...d.interventions] })
        }}
      />
    </>
  )
}
