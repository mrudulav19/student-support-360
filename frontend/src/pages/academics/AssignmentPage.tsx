import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ArrowLeft, Pencil, Trash2 } from 'lucide-react'
import { PercentBadge, StatusBadge, Table, Td } from '../../components/data'
import { ConfirmDialog, FormModal, SelectField, TextAreaField } from '../../components/forms'
import { Alert, Button, Card, Spinner, TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDateTime, formatMarks, fromDateTimeInput, toDateTimeInput } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import { SUBMISSION_LABELS, SUBMISSION_STATUSES, type AssignmentDetail, type Submission, type SubmissionStatus } from '../../types'
import { AssignmentFormModal } from './AssignmentFormModal'

function SubmissionModal({
  assignment,
  submission,
  onClose,
  onSaved,
}: {
  assignment: AssignmentDetail
  submission: Submission | null
  onClose: () => void
  onSaved: () => void
}) {
  const [status, setStatus] = useState<SubmissionStatus>('submitted')
  const [submittedAt, setSubmittedAt] = useState('')
  const [marks, setMarks] = useState('')
  const [comments, setComments] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const { run, busy, error, setError } = useAction()

  useEffect(() => {
    if (!submission) return
    setFormError(null)
    setError(null)
    setStatus(submission.status === 'not_submitted' ? 'submitted' : submission.status)
    setSubmittedAt(toDateTimeInput(submission.submitted_at ?? new Date().toISOString()))
    setMarks(submission.marks_obtained !== null ? String(submission.marks_obtained) : '')
    setComments(submission.teacher_comments)
  }, [submission, setError])

  async function submit() {
    if (!submission) return
    const hasMarks = marks.trim() !== ''
    const value = Number(marks)
    if (status === 'graded' && !hasMarks) return setFormError('Enter marks obtained to mark this as graded')
    if (hasMarks && !(value >= 0 && value <= assignment.max_marks)) return setFormError(`Marks must be between 0 and ${formatMarks(assignment.max_marks)}`)
    if (status !== 'not_submitted' && !submittedAt) return setFormError('Enter when it was submitted')
    setFormError(null)
    const body =
      status === 'not_submitted'
        ? { status, teacher_comments: comments.trim() }
        : { status, submitted_at: fromDateTimeInput(submittedAt), marks_obtained: hasMarks ? value : null, teacher_comments: comments.trim() }
    const saved = await run(() => apiFetch(`/api/assignments/${assignment.id}/submissions/${submission.student_id}`, { method: 'PUT', body }))
    if (saved) {
      onSaved()
      onClose()
    }
  }

  return (
    <FormModal title={`Record submission · ${submission?.full_name ?? ''}`} open={submission !== null} onClose={onClose} onSubmit={() => void submit()} saving={busy} error={formError ?? error}>
      <SelectField id="sub-status" label="Submission status" value={status} onChange={(e) => setStatus(e.target.value as SubmissionStatus)}>
        {SUBMISSION_STATUSES.map((s) => (
          <option key={s} value={s}>
            {SUBMISSION_LABELS[s]}
          </option>
        ))}
      </SelectField>
      {status !== 'not_submitted' && (
        <>
          <TextField id="sub-at" label="Submitted at" type="datetime-local" value={submittedAt} onChange={(e) => setSubmittedAt(e.target.value)} />
          <p className="-mt-2 text-xs text-slate-500">Deadline: {formatDateTime(assignment.due_at)}. Anything after it is recorded as a late submission automatically.</p>
          <TextField id="sub-marks" label={`Marks obtained (out of ${formatMarks(assignment.max_marks)})`} type="number" min={0} max={assignment.max_marks} step="0.5" value={marks} onChange={(e) => setMarks(e.target.value)} />
        </>
      )}
      <TextAreaField id="sub-comments" label="Teacher comments" value={comments} maxLength={2000} onChange={(e) => setComments(e.target.value)} />
    </FormModal>
  )
}

export function AssignmentPage() {
  const { assignmentId = '' } = useParams()
  const navigate = useNavigate()
  const { data, error, loading, reload } = useApi<AssignmentDetail>(`/api/assignments/${encodeURIComponent(assignmentId)}`)
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [recording, setRecording] = useState<Submission | null>(null)
  const del = useAction()

  if (loading && !data) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data) return null

  async function confirmDelete() {
    const ok = await del.run(() => apiFetch(`/api/assignments/${assignmentId}`, { method: 'DELETE' }))
    if (ok !== undefined) navigate(`/courses/${data!.course_id}`, { replace: true })
  }

  return (
    <>
      <Link to={`/courses/${data.course_id}`} className="mb-4 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-4 w-4" aria-hidden /> {data.course_code}
      </Link>
      <Card className="mb-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">{data.course_code} · Assignment</p>
            <h1 className="text-2xl font-semibold tracking-tight">{data.title}</h1>
            <p className="mt-1 text-sm text-slate-500">
              Deadline {formatDateTime(data.due_at)} · Maximum marks {formatMarks(data.max_marks)}
            </p>
            {data.description && <p className="mt-3 max-w-2xl whitespace-pre-line text-sm text-slate-700">{data.description}</p>}
          </div>
          {data.can_manage && (
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => setEditing(true)}>
                <Pencil className="h-4 w-4" aria-hidden /> Edit
              </Button>
              <Button variant="secondary" onClick={() => setDeleting(true)}>
                <Trash2 className="h-4 w-4" aria-hidden /> Delete
              </Button>
            </div>
          )}
        </div>
        <dl className="mt-4 grid grid-cols-2 gap-4 text-sm sm:grid-cols-5">
          {[
            ['Submitted', `${data.submitted} / ${data.enrolled}`],
            ['Late', data.late],
            ['Graded', data.graded],
            ['Missing', data.missing],
          ].map(([label, value]) => (
            <div key={label as string}>
              <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
              <dd className="text-lg font-semibold">{value}</dd>
            </div>
          ))}
          <div>
            <dt className="text-xs uppercase tracking-wide text-slate-500">Average</dt>
            <dd className="text-lg">
              <PercentBadge value={data.average_percentage} />
            </dd>
          </div>
        </dl>
      </Card>

      <Table head={['Student', 'Status', 'Submitted at', 'Marks', 'Comments', '']}>
        {data.submissions.map((s) => {
          const missing = s.status === 'not_submitted' && new Date(data.due_at) < new Date()
          return (
            <tr key={s.student_id}>
              <Td>
                <p className="font-medium">{s.full_name}</p>
                <p className="font-mono text-xs text-slate-500">{s.student_code}</p>
              </Td>
              <Td>
                <div className="flex flex-wrap gap-1">
                  {missing ? <StatusBadge status="missing" label="Missing" /> : <StatusBadge status={s.status} />}
                  {s.status === 'graded' && s.is_late && <StatusBadge status="late" label="Late" />}
                </div>
              </Td>
              <Td className="whitespace-nowrap">{formatDateTime(s.submitted_at)}</Td>
              <Td className="whitespace-nowrap">
                {s.marks_obtained !== null ? (
                  <>
                    {formatMarks(s.marks_obtained)} <span className="text-slate-400">·</span> <PercentBadge value={s.percentage} />
                  </>
                ) : (
                  '—'
                )}
              </Td>
              <Td className="max-w-xs text-slate-600">{s.teacher_comments || '—'}</Td>
              <Td className="text-right">
                <Button variant="secondary" className="px-3 py-1.5" onClick={() => setRecording(s)}>
                  Record
                </Button>
              </Td>
            </tr>
          )
        })}
      </Table>
      {data.submissions.length === 0 && <p className="mt-3 text-sm text-slate-500">No students are enrolled in this course.</p>}

      <SubmissionModal assignment={data} submission={recording} onClose={() => setRecording(null)} onSaved={reload} />
      <AssignmentFormModal open={editing} courseId={data.course_id} assignment={data} onClose={() => setEditing(false)} onSaved={reload} />
      <ConfirmDialog
        open={deleting}
        title="Delete assignment"
        message={<>Delete <strong>{data.title}</strong> and all its recorded submissions?</>}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleting(false)}
        busy={del.busy}
        error={del.error}
      />
    </>
  )
}
