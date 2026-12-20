import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ArrowLeft, Pencil, Trash2 } from 'lucide-react'
import { PercentBadge, Table, Td } from '../../components/data'
import { ConfirmDialog } from '../../components/forms'
import { Alert, Button, Card, Spinner } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDate, formatMarks } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import type { ExamDetail, ExamResultRow } from '../../types'
import { ExamFormModal } from './ExamFormModal'

function ResultRow({ exam, row, onSaved }: { exam: ExamDetail; row: ExamResultRow; onSaved: () => void }) {
  const [marks, setMarks] = useState(row.marks_obtained !== null ? String(row.marks_obtained) : '')
  const [remarks, setRemarks] = useState(row.remarks)
  const [rowError, setRowError] = useState<string | null>(null)
  const save = useAction()
  const remove = useAction()

  useEffect(() => {
    setMarks(row.marks_obtained !== null ? String(row.marks_obtained) : '')
    setRemarks(row.remarks)
  }, [row])

  const dirty = marks !== (row.marks_obtained !== null ? String(row.marks_obtained) : '') || remarks !== row.remarks

  async function onSave() {
    const value = Number(marks)
    if (marks.trim() === '' || !(value >= 0 && value <= exam.max_marks)) {
      setRowError(`Enter marks between 0 and ${formatMarks(exam.max_marks)}`)
      return
    }
    setRowError(null)
    const ok = await save.run(() =>
      apiFetch(`/api/exams/${exam.id}/results/${row.student_id}`, { method: 'PUT', body: { marks_obtained: value, remarks: remarks.trim() } }),
    )
    if (ok) onSaved()
  }

  async function onRemove() {
    const ok = await remove.run(() => apiFetch(`/api/exams/${exam.id}/results/${row.student_id}`, { method: 'DELETE' }))
    if (ok !== undefined) onSaved()
  }

  const err = rowError ?? save.error ?? remove.error
  return (
    <tr>
      <Td>
        <p className="font-medium">{row.full_name}</p>
        <p className="font-mono text-xs text-slate-500">{row.student_code}</p>
      </Td>
      <Td>
        <input
          aria-label={`Marks for ${row.full_name}`}
          type="number"
          min={0}
          max={exam.max_marks}
          step="0.5"
          value={marks}
          onChange={(e) => setMarks(e.target.value)}
          className="w-24 rounded-lg border border-slate-300 px-2 py-1 text-sm"
        />
        <span className="ml-1 text-xs text-slate-500">/ {formatMarks(exam.max_marks)}</span>
        {err && <p className="mt-1 text-xs text-rose-600">{err}</p>}
      </Td>
      <Td>
        <PercentBadge value={row.percentage} />
      </Td>
      <Td>
        <input
          aria-label={`Remarks for ${row.full_name}`}
          value={remarks}
          maxLength={1000}
          onChange={(e) => setRemarks(e.target.value)}
          className="w-full min-w-40 rounded-lg border border-slate-300 px-2 py-1 text-sm"
        />
      </Td>
      <Td className="whitespace-nowrap text-right">
        <Button className="px-3 py-1.5" disabled={!dirty} loading={save.busy} onClick={() => void onSave()}>
          Save
        </Button>
        {row.marks_obtained !== null && (
          <button type="button" className="ml-1 rounded p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700" aria-label={`Remove result for ${row.full_name}`} onClick={() => void onRemove()}>
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </Td>
    </tr>
  )
}

export function ExamPage() {
  const { examId = '' } = useParams()
  const navigate = useNavigate()
  const { data, error, loading, reload } = useApi<ExamDetail>(`/api/exams/${encodeURIComponent(examId)}`)
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const del = useAction()

  if (loading && !data) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data) return null

  async function confirmDelete() {
    const ok = await del.run(() => apiFetch(`/api/exams/${examId}`, { method: 'DELETE' }))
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
            <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
              {data.course_code} · {data.subject}
            </p>
            <h1 className="text-2xl font-semibold tracking-tight">{data.name}</h1>
            <p className="mt-1 text-sm text-slate-500">
              {formatDate(data.exam_date)} · Maximum marks {formatMarks(data.max_marks)} · {data.results_entered} of {data.enrolled} results entered · Average{' '}
              <PercentBadge value={data.average_percentage} />
            </p>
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
      </Card>
      <Table head={['Student', 'Marks obtained', 'Percentage', 'Teacher remarks', '']}>
        {data.results.map((r) => (
          <ResultRow key={r.student_id} exam={data} row={r} onSaved={reload} />
        ))}
      </Table>
      {data.results.length === 0 && <p className="mt-3 text-sm text-slate-500">No students are enrolled in this course.</p>}
      <ExamFormModal open={editing} courseId={data.course_id} exam={data} onClose={() => setEditing(false)} onSaved={reload} />
      <ConfirmDialog
        open={deleting}
        title="Delete examination"
        message={<>Delete <strong>{data.name}</strong> and all its results?</>}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleting(false)}
        busy={del.busy}
        error={del.error}
      />
    </>
  )
}
