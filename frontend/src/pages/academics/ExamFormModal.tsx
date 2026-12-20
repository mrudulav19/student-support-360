import { useEffect, useState } from 'react'
import { FormModal } from '../../components/forms'
import { TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { useAction } from '../../lib/useAction'
import type { Exam } from '../../types'

export function ExamFormModal({
  open,
  courseId,
  exam,
  onClose,
  onSaved,
}: {
  open: boolean
  courseId: string
  exam?: Exam
  onClose: () => void
  onSaved: () => void
}) {
  const [values, setValues] = useState({ name: '', max_marks: '', exam_date: '' })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const { run, busy, error, setError } = useAction()

  useEffect(() => {
    if (!open) return
    setErrors({})
    setError(null)
    setValues(exam ? { name: exam.name, max_marks: String(exam.max_marks), exam_date: exam.exam_date } : { name: '', max_marks: '', exam_date: '' })
  }, [open, exam, setError])

  async function submit() {
    const found: Record<string, string> = {}
    if (values.name.trim().length < 2) found.name = 'Enter an examination name'
    const max = Number(values.max_marks)
    if (!values.max_marks || !(max > 0 && max <= 1000)) found.max_marks = 'Maximum marks must be between 0 and 1000'
    if (!values.exam_date) found.exam_date = 'Choose the examination date'
    setErrors(found)
    if (Object.keys(found).length) return
    const body = { name: values.name.trim(), max_marks: max, exam_date: values.exam_date }
    const saved = await run(() =>
      exam ? apiFetch(`/api/exams/${exam.id}`, { method: 'PATCH', body }) : apiFetch(`/api/courses/${courseId}/exams`, { method: 'POST', body }),
    )
    if (saved) {
      onSaved()
      onClose()
    }
  }

  return (
    <FormModal title={exam ? 'Edit examination' : 'New examination'} open={open} onClose={onClose} onSubmit={() => void submit()} saving={busy} error={error}>
      <TextField id="ex-name" label="Examination name" placeholder="Mid-term examination" value={values.name} onChange={(e) => setValues((v) => ({ ...v, name: e.target.value }))} error={errors.name} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="ex-max" label="Maximum marks" type="number" min={1} max={1000} step="0.5" value={values.max_marks} onChange={(e) => setValues((v) => ({ ...v, max_marks: e.target.value }))} error={errors.max_marks} />
        <TextField id="ex-date" label="Date" type="date" value={values.exam_date} onChange={(e) => setValues((v) => ({ ...v, exam_date: e.target.value }))} error={errors.exam_date} />
      </div>
    </FormModal>
  )
}
