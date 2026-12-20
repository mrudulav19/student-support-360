import { useEffect, useState } from 'react'
import { FormModal, TextAreaField } from '../../components/forms'
import { TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { fromDateTimeInput, toDateTimeInput } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import type { Assignment } from '../../types'

export function AssignmentFormModal({
  open,
  courseId,
  assignment,
  onClose,
  onSaved,
}: {
  open: boolean
  courseId: string
  assignment?: Assignment
  onClose: () => void
  onSaved: () => void
}) {
  const [values, setValues] = useState({ title: '', description: '', max_marks: '', due_at: '' })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const { run, busy, error, setError } = useAction()

  useEffect(() => {
    if (!open) return
    setErrors({})
    setError(null)
    setValues(
      assignment
        ? { title: assignment.title, description: assignment.description, max_marks: String(assignment.max_marks), due_at: toDateTimeInput(assignment.due_at) }
        : { title: '', description: '', max_marks: '', due_at: '' },
    )
  }, [open, assignment, setError])

  async function submit() {
    const found: Record<string, string> = {}
    if (values.title.trim().length < 2) found.title = 'Enter a title'
    const max = Number(values.max_marks)
    if (!values.max_marks || !(max > 0 && max <= 1000)) found.max_marks = 'Maximum marks must be between 0 and 1000'
    if (!values.due_at) found.due_at = 'Choose a submission deadline'
    setErrors(found)
    if (Object.keys(found).length) return
    const body = { title: values.title.trim(), description: values.description.trim(), max_marks: max, due_at: fromDateTimeInput(values.due_at) }
    const saved = await run(() =>
      assignment
        ? apiFetch(`/api/assignments/${assignment.id}`, { method: 'PATCH', body })
        : apiFetch(`/api/courses/${courseId}/assignments`, { method: 'POST', body }),
    )
    if (saved) {
      onSaved()
      onClose()
    }
  }

  return (
    <FormModal title={assignment ? 'Edit assignment' : 'New assignment'} open={open} onClose={onClose} onSubmit={() => void submit()} saving={busy} error={error}>
      <TextField id="as-title" label="Assignment title" value={values.title} onChange={(e) => setValues((v) => ({ ...v, title: e.target.value }))} error={errors.title} />
      <TextAreaField id="as-desc" label="Description (optional)" value={values.description} maxLength={4000} onChange={(e) => setValues((v) => ({ ...v, description: e.target.value }))} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="as-max" label="Maximum marks" type="number" min={1} max={1000} step="0.5" value={values.max_marks} onChange={(e) => setValues((v) => ({ ...v, max_marks: e.target.value }))} error={errors.max_marks} />
        <TextField id="as-due" label="Submission deadline" type="datetime-local" value={values.due_at} onChange={(e) => setValues((v) => ({ ...v, due_at: e.target.value }))} error={errors.due_at} />
      </div>
    </FormModal>
  )
}
