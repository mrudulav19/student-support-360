import { useEffect, useState } from 'react'
import { FormModal, SelectField } from '../../components/forms'
import { TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { titleCase } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { validateEmail, validateFullName } from '../../lib/validation'
import { ACCOUNT_STATUSES, type AccountStatus, type StudentDetail } from '../../types'

interface Values {
  student_code: string
  full_name: string
  email: string
  program: string
  department: string
  semester: string
  enrollment_year: string
  account_status: AccountStatus
}

const EMPTY: Values = {
  student_code: '',
  full_name: '',
  email: '',
  program: '',
  department: '',
  semester: '',
  enrollment_year: String(new Date().getFullYear()),
  account_status: 'active',
}

function fromStudent(s: StudentDetail): Values {
  return {
    student_code: s.student_code,
    full_name: s.full_name,
    email: s.email ?? '',
    program: s.program,
    department: s.department,
    semester: s.semester ? String(s.semester) : '',
    enrollment_year: s.enrollment_year ? String(s.enrollment_year) : '',
    account_status: s.account_status,
  }
}

function validateStudent(v: Values): Partial<Record<keyof Values, string>> {
  const errors: Partial<Record<keyof Values, string>> = {}
  const name = validateFullName(v.full_name)
  if (name) errors.full_name = name
  const email = validateEmail(v.email)
  if (email) errors.email = email
  if (v.student_code && !/^[A-Za-z0-9-]{2,30}$/.test(v.student_code.trim()))
    errors.student_code = 'Use 2–30 letters, numbers or hyphens'
  if (v.semester && !(Number(v.semester) >= 1 && Number(v.semester) <= 12)) errors.semester = 'Semester must be 1–12'
  if (v.enrollment_year && !(Number(v.enrollment_year) >= 1990 && Number(v.enrollment_year) <= 2100))
    errors.enrollment_year = 'Enter a year between 1990 and 2100'
  return errors
}

/** Create a student (no `student`) or edit one. Calls onSaved with the saved record. */
export function StudentFormModal({
  open,
  onClose,
  student,
  onSaved,
}: {
  open: boolean
  onClose: () => void
  student?: StudentDetail
  onSaved: (s: StudentDetail) => void
}) {
  const [values, setValues] = useState<Values>(EMPTY)
  const [errors, setErrors] = useState<Partial<Record<keyof Values, string>>>({})
  const { run, busy, error, setError } = useAction()

  useEffect(() => {
    if (open) {
      setValues(student ? fromStudent(student) : EMPTY)
      setErrors({})
      setError(null)
    }
  }, [open, student, setError])

  const set = (key: keyof Values) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [key]: e.target.value }))
  const emailLocked = Boolean(student?.has_account)

  async function submit() {
    const found = validateStudent(values)
    setErrors(found)
    if (Object.keys(found).length) return
    const body = {
      ...(values.student_code.trim() ? { student_code: values.student_code.trim() } : {}),
      full_name: values.full_name.trim(),
      ...(emailLocked ? {} : { email: values.email.trim() }),
      program: values.program.trim(),
      department: values.department.trim(),
      semester: values.semester ? Number(values.semester) : null,
      enrollment_year: values.enrollment_year ? Number(values.enrollment_year) : null,
      account_status: values.account_status,
    }
    const saved = await run(() =>
      student
        ? apiFetch<StudentDetail>(`/api/students/${student.id}`, { method: 'PATCH', body })
        : apiFetch<StudentDetail>('/api/students', { method: 'POST', body }),
    )
    if (saved) {
      onSaved(saved)
      onClose()
    }
  }

  return (
    <FormModal
      title={student ? 'Edit student' : 'Add student'}
      open={open}
      onClose={onClose}
      onSubmit={() => void submit()}
      saving={busy}
      error={error}
      submitLabel={student ? 'Save changes' : 'Add student'}
      size="lg"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="st-code" label={student ? 'Student ID' : 'Student ID (blank = automatic)'} value={values.student_code} onChange={set('student_code')} error={errors.student_code} />
        <TextField id="st-name" label="Full name" value={values.full_name} onChange={set('full_name')} error={errors.full_name} />
        <div className="sm:col-span-2">
          <TextField
            id="st-email"
            label="Email"
            type="email"
            value={values.email}
            onChange={set('email')}
            error={errors.email}
            disabled={emailLocked}
          />
          {emailLocked && <p className="mt-1 text-xs text-slate-500">This student signs in with this email, so it can only be changed from their account.</p>}
        </div>
        <TextField id="st-program" label="Course (programme)" placeholder="e.g. B.Tech Computer Science" value={values.program} onChange={set('program')} />
        <TextField id="st-dept" label="Department" value={values.department} onChange={set('department')} />
        <TextField id="st-sem" label="Semester" type="number" min={1} max={12} value={values.semester} onChange={set('semester')} error={errors.semester} />
        <TextField id="st-year" label="Enrollment year" type="number" min={1990} max={2100} value={values.enrollment_year} onChange={set('enrollment_year')} error={errors.enrollment_year} />
        <SelectField id="st-status" label="Account status" value={values.account_status} onChange={set('account_status')}>
          {ACCOUNT_STATUSES.map((s) => (
            <option key={s} value={s}>
              {titleCase(s)}
            </option>
          ))}
        </SelectField>
      </div>
    </FormModal>
  )
}
