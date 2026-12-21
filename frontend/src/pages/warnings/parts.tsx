import { useState } from 'react'
import { AlertOctagon, AlertTriangle, BookOpenCheck, CalendarCheck, CheckCircle2, ClipboardList, Info, type LucideIcon } from 'lucide-react'
import { FormModal, SelectField, TextAreaField } from '../../components/forms'
import { Button, TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDate, formatDateTime } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import type { Intervention, InterventionStatus, WarningCategory, WarningIndicator } from '../../types'
import { CATEGORY_LABELS, STATUS_LABELS } from './labels'

const CATEGORY_STYLE: Record<WarningCategory, { icon: LucideIcon; className: string }> = {
  on_track: { icon: CheckCircle2, className: 'bg-emerald-50 text-emerald-800 ring-emerald-600/20' },
  needs_attention: { icon: AlertTriangle, className: 'bg-amber-50 text-amber-900 ring-amber-600/30' },
  support_recommended: { icon: AlertOctagon, className: 'bg-rose-50 text-rose-800 ring-rose-600/20' },
}

export function CategoryBadge({ category, size = 'sm' }: { category: WarningCategory; size?: 'sm' | 'lg' }) {
  const { icon: Icon, className } = CATEGORY_STYLE[category]
  const sizing = size === 'lg' ? 'px-3 py-1 text-sm' : 'px-2 py-0.5 text-xs'
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full font-medium ring-1 ring-inset ${sizing} ${className}`}>
      <Icon className={size === 'lg' ? 'h-4 w-4' : 'h-3.5 w-3.5'} aria-hidden /> {CATEGORY_LABELS[category]}
    </span>
  )
}

const AREA: Record<WarningIndicator['area'], { icon: LucideIcon; label: string }> = {
  attendance: { icon: CalendarCheck, label: 'Attendance' },
  assignments: { icon: ClipboardList, label: 'Assignments' },
  exams: { icon: BookOpenCheck, label: 'Examinations' },
}

export function IndicatorList({ indicators, compact = false }: { indicators: WarningIndicator[]; compact?: boolean }) {
  if (indicators.length === 0) {
    return <p className="text-sm text-slate-500">No warning indicators. Every area is within the configured thresholds.</p>
  }
  return (
    <ul className={compact ? 'space-y-1' : 'space-y-2'}>
      {indicators.map((i) => {
        const { icon: Icon, label } = AREA[i.area]
        return (
          <li key={i.code} className="flex items-start gap-2 text-sm text-slate-800">
            <Icon className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-label={label} />
            <span className="flex-1">{i.reason}</span>
            {!compact && (
              <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-xs font-medium text-slate-600">
                +{i.points} {i.points === 1 ? 'point' : 'points'}
              </span>
            )}
          </li>
        )
      })}
    </ul>
  )
}

export function Disclaimer() {
  return (
    <p className="flex items-start gap-2 rounded-lg bg-slate-100 px-3 py-2 text-xs text-slate-600">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
      Warnings are indicators to guide supportive conversations, not predictions that a student will drop out. Students see only a gentle
      check-in with plain reasons and tips, never the category, score or your notes.
    </p>
  )
}

const STATUS_TONE: Record<InterventionStatus, string> = {
  pending: 'bg-slate-100 text-slate-700',
  in_progress: 'bg-sky-50 text-sky-800',
  follow_up_scheduled: 'bg-violet-50 text-violet-800',
  resolved: 'bg-emerald-50 text-emerald-800',
}

export function InterventionStatusBadge({ status }: { status: InterventionStatus }) {
  return <span className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_TONE[status]}`}>{STATUS_LABELS[status]}</span>
}

const STATUSES: InterventionStatus[] = ['pending', 'in_progress', 'follow_up_scheduled', 'resolved']

export function NewInterventionModal({
  studentId,
  open,
  onClose,
  onSaved,
  suggestedTitle,
}: {
  studentId: string
  open: boolean
  onClose: () => void
  onSaved: (i: Intervention) => void
  suggestedTitle: string
}) {
  const [title, setTitle] = useState(suggestedTitle)
  const [status, setStatus] = useState<InterventionStatus>('pending')
  const [followUp, setFollowUp] = useState('')
  const [note, setNote] = useState('')
  const { run, busy, error, setError } = useAction()

  async function submit() {
    if (title.trim().length < 3) return setError('Give the intervention a short title (at least 3 characters).')
    if (status === 'follow_up_scheduled' && !followUp) return setError('Choose a follow-up date to schedule a follow-up.')
    const saved = await run(() =>
      apiFetch<Intervention>(`/api/students/${studentId}/interventions`, {
        method: 'POST',
        body: { title: title.trim(), status, follow_up_date: followUp || null, note: note.trim() || null },
      }),
    )
    if (saved) {
      onSaved(saved)
      setNote('')
      setFollowUp('')
      setStatus('pending')
    }
  }

  return (
    <FormModal title="Record an intervention" open={open} onClose={onClose} onSubmit={() => void submit()} saving={busy} error={error} submitLabel="Save intervention">
      <div className="grid gap-4">
        <TextField id="iv-title" label="What is planned" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required />
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField id="iv-status" label="Status" value={status} onChange={(e) => setStatus(e.target.value as InterventionStatus)}>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </SelectField>
          <TextField id="iv-follow" label="Follow-up date" type="date" value={followUp} onChange={(e) => setFollowUp(e.target.value)} />
        </div>
        <TextAreaField
          id="iv-note"
          label="Note (optional)"
          rows={4}
          maxLength={4000}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Keep it factual and supportive. Do not record health details or private counselling information."
        />
      </div>
    </FormModal>
  )
}

export function InterventionCard({ intervention, onChange, showStudent = false }: { intervention: Intervention; onChange: (i: Intervention) => void; showStudent?: boolean }) {
  const [status, setStatus] = useState<InterventionStatus>(intervention.status)
  const [followUp, setFollowUp] = useState(intervention.follow_up_date ?? '')
  const [note, setNote] = useState('')
  const { run, busy, error, setError } = useAction()
  const dirty = status !== intervention.status || followUp !== (intervention.follow_up_date ?? '') || note.trim() !== ''

  async function save() {
    if (status === 'follow_up_scheduled' && !followUp) return setError('Choose a follow-up date to schedule a follow-up.')
    const body: Record<string, unknown> = {}
    if (status !== intervention.status) body.status = status
    if (followUp !== (intervention.follow_up_date ?? '')) body.follow_up_date = followUp || null
    if (note.trim()) body.note = note.trim()
    const saved = await run(() => apiFetch<Intervention>(`/api/interventions/${intervention.id}`, { method: 'PATCH', body }))
    if (saved) {
      setNote('')
      onChange(saved)
    }
  }

  return (
    <article className="rounded-lg border border-slate-200 p-4" aria-label={intervention.title}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-medium text-slate-900">{intervention.title}</h3>
          <p className="text-xs text-slate-500">
            {showStudent && intervention.student_name ? `${intervention.student_name} · ` : ''}
            Opened {formatDate(intervention.created_at)}
            {intervention.created_by_name ? ` by ${intervention.created_by_name}` : ''}
            {intervention.follow_up_date ? ` · follow-up ${formatDate(intervention.follow_up_date)}` : ''}
          </p>
        </div>
        <InterventionStatusBadge status={intervention.status} />
      </div>
      {intervention.notes.length > 0 && (
        <ol className="mt-3 space-y-2 border-l-2 border-slate-200 pl-3">
          {intervention.notes.map((n) => (
            <li key={n.id} className="text-sm">
              <p className="text-slate-800">{n.body}</p>
              <p className="text-xs text-slate-500">
                {n.author_name ?? 'Staff'} · {formatDateTime(n.created_at)}
                {n.status_change ? ` · status: ${STATUS_LABELS[n.status_change]}` : ''}
              </p>
            </li>
          ))}
        </ol>
      )}
      <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr]">
        <SelectField id={`st-${intervention.id}`} label="Status" value={status} onChange={(e) => setStatus(e.target.value as InterventionStatus)}>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABELS[s]}
            </option>
          ))}
        </SelectField>
        <TextField id={`fu-${intervention.id}`} label="Follow-up date" type="date" value={followUp} onChange={(e) => setFollowUp(e.target.value)} />
      </div>
      <div className="mt-3">
        <TextAreaField id={`note-${intervention.id}`} label="Add a note" rows={2} maxLength={4000} value={note} onChange={(e) => setNote(e.target.value)} />
      </div>
      {error && <p className="mt-2 text-sm text-rose-700">{error}</p>}
      <div className="mt-3 flex justify-end">
        <Button onClick={() => void save()} loading={busy} disabled={!dirty}>
          Save update
        </Button>
      </div>
    </article>
  )
}
