import { useEffect, useState } from 'react'
import { FormModal, SelectField } from '../../components/forms'
import { TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import type { Course, TeacherOption, Term } from '../../types'

interface Values {
  code: string
  title: string
  department: string
  semester: string
  credits: string
  teacher_id: string
  term_id: string
}

export function CourseFormModal({
  open,
  onClose,
  course,
  onSaved,
}: {
  open: boolean
  onClose: () => void
  course?: Course
  onSaved: (c: Course) => void
}) {
  const teachers = useApi<TeacherOption[]>(open ? '/api/teachers' : null)
  const terms = useApi<Term[]>(open ? '/api/terms' : null)
  const [values, setValues] = useState<Values>({ code: '', title: '', department: '', semester: '', credits: '3', teacher_id: '', term_id: '' })
  const [errors, setErrors] = useState<Partial<Record<keyof Values, string>>>({})
  const { run, busy, error, setError } = useAction()

  useEffect(() => {
    if (!open) return
    setErrors({})
    setError(null)
    setValues(
      course
        ? {
            code: course.code,
            title: course.title,
            department: course.department,
            semester: course.semester ? String(course.semester) : '',
            credits: String(course.credits),
            teacher_id: course.teacher_id ?? '',
            term_id: course.term_id ?? '',
          }
        : { code: '', title: '', department: '', semester: '', credits: '3', teacher_id: '', term_id: '' },
    )
  }, [open, course, setError])

  const set = (key: keyof Values) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [key]: e.target.value }))

  async function submit() {
    const found: Partial<Record<keyof Values, string>> = {}
    if (!/^[A-Za-z0-9-]{2,20}$/.test(values.code.trim())) found.code = 'Use 2–20 letters, numbers or hyphens'
    if (values.title.trim().length < 2) found.title = 'Enter a course title'
    if (values.semester && !(Number(values.semester) >= 1 && Number(values.semester) <= 12)) found.semester = 'Semester must be 1–12'
    if (!(Number(values.credits) >= 0 && Number(values.credits) <= 30) || values.credits === '') found.credits = 'Credits must be 0–30'
    setErrors(found)
    if (Object.keys(found).length) return
    const body = {
      code: values.code.trim().toUpperCase(),
      title: values.title.trim(),
      department: values.department.trim(),
      semester: values.semester ? Number(values.semester) : null,
      credits: Number(values.credits),
      teacher_id: values.teacher_id || null,
      term_id: values.term_id || null,
    }
    const saved = await run(() =>
      course ? apiFetch<Course>(`/api/courses/${course.id}`, { method: 'PATCH', body }) : apiFetch<Course>('/api/courses', { method: 'POST', body }),
    )
    if (saved) {
      onSaved(saved)
      onClose()
    }
  }

  return (
    <FormModal title={course ? 'Edit course' : 'Add course'} open={open} onClose={onClose} onSubmit={() => void submit()} saving={busy} error={error ?? teachers.error ?? terms.error} size="lg">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="c-code" label="Course code" placeholder="CS201" value={values.code} onChange={set('code')} error={errors.code} />
        <TextField id="c-title" label="Title (subject)" value={values.title} onChange={set('title')} error={errors.title} />
        <TextField id="c-dept" label="Department" value={values.department} onChange={set('department')} />
        <TextField id="c-credits" label="Credits" type="number" min={0} max={30} value={values.credits} onChange={set('credits')} error={errors.credits} />
        <TextField id="c-sem" label="Semester (level)" type="number" min={1} max={12} value={values.semester} onChange={set('semester')} error={errors.semester} />
        <SelectField id="c-term" label="Academic semester" value={values.term_id} onChange={set('term_id')}>
          <option value="">Not set</option>
          {(terms.data ?? []).map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </SelectField>
        <div className="sm:col-span-2">
          <SelectField id="c-teacher" label="Teacher" value={values.teacher_id} onChange={set('teacher_id')}>
            <option value="">Not assigned</option>
            {(teachers.data ?? []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.full_name || t.email}
                {t.department ? ` · ${t.department}` : ''}
              </option>
            ))}
          </SelectField>
        </div>
      </div>
    </FormModal>
  )
}
