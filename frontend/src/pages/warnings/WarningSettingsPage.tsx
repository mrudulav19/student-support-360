import { useState } from 'react'
import { Link } from 'react-router'
import { ArrowLeft } from 'lucide-react'
import { Alert, Button, Card, PageHeader, Spinner, TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import type { WarningSettings } from '../../types'

type Key = Exclude<keyof WarningSettings, 'updated_at' | 'can_edit'>

const GROUPS: { title: string; fields: { key: Key; label: string; hint: string; unit?: string; points?: string }[] }[] = [
  {
    title: 'Attendance',
    fields: [
      { key: 'attendance_threshold', label: 'Attendance threshold', unit: '%', hint: 'Below this is low attendance.', points: '+2 points' },
      { key: 'attendance_severe', label: 'Serious attendance level', unit: '%', hint: 'Below this counts as serious.', points: '+3 points instead' },
      { key: 'min_attendance_sessions', label: 'Sessions before judging attendance', hint: 'Present + absent records needed first.' },
      { key: 'recent_days', label: 'Recent period (days)', hint: 'Window for repeated absences and declining attendance.' },
      { key: 'repeated_absences', label: 'Repeated absences', hint: 'Absences within the recent period.', points: '+1 point' },
    ],
  },
  {
    title: 'Assignments',
    fields: [
      { key: 'missing_assignments', label: 'Several missing assignments', hint: 'Past the deadline and not submitted.', points: '+2 points' },
      { key: 'missing_assignments_severe', label: 'Serious number missing', hint: 'Counts as serious.', points: '+3 points instead' },
      { key: 'late_submissions', label: 'Repeated late submissions', hint: 'Late submissions in total.', points: '+1 point' },
      { key: 'assignment_benchmark', label: 'Assignment benchmark', unit: '%', hint: 'Average below this is low.', points: '+2 points' },
    ],
  },
  {
    title: 'Examinations',
    fields: [
      { key: 'exam_benchmark', label: 'Academic benchmark', unit: '%', hint: 'Average below this is low (+2). Each result below it counts as poor.', points: '+2 points' },
      { key: 'min_results', label: 'Marks needed before judging an average', hint: 'Stops one isolated low score from raising a warning. Also the number of poor results that counts as repeated (+1).' },
    ],
  },
  {
    title: 'Trends and categories',
    fields: [
      { key: 'decline_points', label: 'Decline (percentage points)', hint: 'A drop this large in recent marks, exams or attendance is declining performance.', points: '+1 point' },
      { key: 'needs_attention_score', label: 'Needs Attention from score', hint: 'Total points needed.' },
      { key: 'support_recommended_score', label: 'Support Recommended from score', hint: 'Total points needed…' },
      { key: 'support_min_areas', label: '…across at least this many areas', hint: 'Areas are attendance, assignments and examinations (1–3).' },
    ],
  },
]

export function WarningSettingsPage() {
  const { data, error, loading, setData } = useApi<WarningSettings>('/api/warnings/settings')
  const [draft, setDraft] = useState<Partial<Record<Key, string>>>({})
  const save = useAction()
  const [saved, setSaved] = useState(false)

  if (loading && !data) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data) return null
  const editable = data.can_edit
  const value = (k: Key) => draft[k] ?? String(data[k])

  async function submit() {
    const body: Record<string, number> = {}
    for (const group of GROUPS) for (const f of group.fields) body[f.key] = Number(value(f.key))
    if (Object.values(body).some((v) => Number.isNaN(v))) return save.setError('Every threshold needs a number.')
    const updated = await save.run(() => apiFetch<WarningSettings>('/api/warnings/settings', { method: 'PUT', body }))
    if (updated) {
      setData(updated)
      setDraft({})
      setSaved(true)
    }
  }

  return (
    <>
      <Link to="/warnings" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Early warnings
      </Link>
      <PageHeader
        title="Warning thresholds and rules"
        description={`Every rule adds points; the total and the number of areas decide the category. Last changed ${formatDateTime(data.updated_at)}.`}
      />
      {!editable && <div className="mb-4"><Alert tone="info">Only administrators can change these thresholds.</Alert></div>}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void submit()
        }}
      >
        <div className="grid gap-4 lg:grid-cols-2">
          {GROUPS.map((g) => (
            <Card key={g.title}>
              <h2 className="mb-3 font-semibold text-slate-900">{g.title}</h2>
              <div className="space-y-4">
                {g.fields.map((f) => (
                  <div key={f.key}>
                    <TextField
                      id={`ws-${f.key}`}
                      label={`${f.label}${f.unit ? ` (${f.unit})` : ''}${f.points ? ` · ${f.points}` : ''}`}
                      type="number"
                      step="any"
                      min={0}
                      value={value(f.key)}
                      disabled={!editable}
                      onChange={(e) => {
                        setSaved(false)
                        setDraft((d) => ({ ...d, [f.key]: e.target.value }))
                      }}
                    />
                    <p className="mt-1 text-xs text-slate-500">{f.hint}</p>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
        {editable && (
          <div className="mt-4 flex items-center justify-end gap-3">
            {save.error && <p className="text-sm text-rose-700">{save.error}</p>}
            {saved && <p className="text-sm text-emerald-700">Saved. Every student has been re-evaluated.</p>}
            <Button type="submit" loading={save.busy} disabled={Object.keys(draft).length === 0}>
              Save thresholds
            </Button>
          </div>
        )}
      </form>
    </>
  )
}
