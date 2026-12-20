import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderApp, signedInAs } from './utils'

const apiFetch = vi.fn()
vi.mock('../lib/api', () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
  ApiError: class extends Error {},
}))

const student = {
  id: 'st-1',
  student_code: 'STU1001',
  full_name: 'Alex Morgan',
  email: 'alex@example.com',
  program: 'B.Tech Computer Science',
  department: 'Computer Science',
  semester: 3,
  enrollment_year: 2025,
  account_status: 'active',
  has_account: true,
}
const summary = {
  total_assignments: 4, submitted_assignments: 2, missing_assignments: 2, late_submissions: 1, assignment_average: 55,
  attendance_sessions: 10, present: 6, absent: 3, leave: 1, attendance_percentage: 66.7, exams_taken: 1, exam_average: 48,
}
const course = {
  id: 'c-1', code: 'CS201', title: 'Data Structures', department: 'Computer Science', semester: 3, credits: 4,
  teacher_id: 't-1', teacher_name: 'Taylor Rivera', term_id: null, term_name: null, enrolled_count: 2, can_manage: true,
}

type Handler = (path: string, init?: { method?: string; body?: unknown }) => unknown
let handler: Handler

beforeEach(() => {
  apiFetch.mockReset()
  handler = (path) => {
    if (path.startsWith('/api/students?') || path === '/api/students') return [student]
    if (path === '/api/students/st-1') return { ...student, courses: [], summary, can_edit: true }
    if (path === '/api/courses/c-1') return course
    if (path.startsWith('/api/courses/c-1/attendance/summary')) return { students: [], history: [] }
    if (path.startsWith('/api/courses/c-1/attendance')) return {
      date: '2026-12-20',
      rows: [
        { student_id: 'st-1', student_code: 'STU1001', full_name: 'Alex Morgan', status: null, remarks: '' },
        { student_id: 'st-2', student_code: 'STU1002', full_name: 'Sam Patel', status: null, remarks: '' },
      ],
    }
    if (path === '/api/courses/c-1/students') return []
    if (path === '/api/students/s1/attendance') return {
      overall_percentage: 75,
      courses: [{ course_id: 'c-1', course_code: 'CS201', course_title: 'Data Structures', present: 3, absent: 1, leave: 0, percentage: 75 }],
      records: [{ date: '2026-12-18', course_id: 'c-1', course_code: 'CS201', status: 'absent', remarks: 'Unwell' }],
    }
    return []
  }
  apiFetch.mockImplementation((path: string, init?: { method?: string; body?: unknown }) => Promise.resolve(handler(path, init)))
})

describe('student directory', () => {
  it('lets administrators add students and validates the form', async () => {
    renderApp('/students', signedInAs('admin'))
    expect(await screen.findByRole('link', { name: 'Alex Morgan' })).toHaveAttribute('href', '/students/st-1')
    await userEvent.click(screen.getByRole('button', { name: /Add student/ }))
    const dialog = screen.getByRole('dialog', { name: 'Add student' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Add student' }))
    expect(within(dialog).getByText('Full name is required')).toBeInTheDocument()
    expect(within(dialog).getByText('Email is required')).toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalledWith('/api/students', expect.objectContaining({ method: 'POST' }))

    await userEvent.type(within(dialog).getByLabelText('Full name'), 'Jamie Rowe')
    await userEvent.type(within(dialog).getByLabelText('Email'), 'jamie@example.com')
    await userEvent.type(within(dialog).getByLabelText('Semester'), '2')
    handler = (_path, init) => (init?.method === 'POST' ? { ...student, id: 'st-9', courses: [], summary, can_edit: true } : [student])
    await userEvent.click(within(dialog).getByRole('button', { name: 'Add student' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/students', {
        method: 'POST',
        body: expect.objectContaining({ full_name: 'Jamie Rowe', email: 'jamie@example.com', semester: 2, account_status: 'active' }),
      }),
    )
  })

  it('shows teachers their students without the add button', async () => {
    renderApp('/students', signedInAs('teacher'))
    expect(await screen.findByText('Students enrolled in your courses')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Add student/ })).not.toBeInTheDocument()
  })

  it('is not available to students', async () => {
    renderApp('/students', signedInAs('student'))
    expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeInTheDocument()
  })
})

describe('student profile', () => {
  it('shows profile fields and academic summary', async () => {
    renderApp('/students/st-1', signedInAs('admin'))
    expect(await screen.findByRole('heading', { name: 'Alex Morgan' })).toBeInTheDocument()
    expect(screen.getByText('B.Tech Computer Science')).toBeInTheDocument()
    expect(screen.getByText('66.7%')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Edit profile/ })).toBeInTheDocument()
  })

  it('locks the email of a student who has a login', async () => {
    renderApp('/students/st-1', signedInAs('admin'))
    await userEvent.click(await screen.findByRole('button', { name: /Edit profile/ }))
    expect(screen.getByLabelText('Email')).toBeDisabled()
  })
})

describe('role access to academic management', () => {
  it.each([
    ['teacher', '/semesters'],
    ['student', '/courses'],
    ['student', '/courses/c-1'],
    ['student', '/assignments/a-1'],
  ] as const)('blocks a %s from %s', async (role, path) => {
    renderApp(path, signedInAs(role))
    expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeInTheDocument()
  })

  it('gives students their own record pages', async () => {
    renderApp('/my/attendance', signedInAs('student'))
    expect(await screen.findByRole('heading', { name: 'My attendance' })).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/students/s1/attendance')
    expect(await screen.findByText('Unwell')).toBeInTheDocument()
    expect(screen.getAllByText('75.0%').length).toBeGreaterThan(0)
  })
})

describe('attendance recording', () => {
  it('marks everyone present and saves the sheet', async () => {
    renderApp('/courses/c-1', signedInAs('teacher'))
    await userEvent.click(await screen.findByRole('tab', { name: 'Attendance' }))
    await screen.findByText('Sam Patel')
    await userEvent.click(screen.getByRole('button', { name: /Mark all present/ }))
    await userEvent.click(within(screen.getByRole('radiogroup', { name: 'Attendance for Sam Patel' })).getByRole('radio', { name: 'Absent' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save attendance' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/courses/c-1/attendance', {
        method: 'PUT',
        body: {
          date: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
          records: [
            { student_id: 'st-1', status: 'present', remarks: '' },
            { student_id: 'st-2', status: 'absent', remarks: '' },
          ],
        },
      }),
    )
  })
})

describe('assignment submissions', () => {
  it('requires marks before a submission can be graded', async () => {
    handler = (path) =>
      path === '/api/assignments/a-1'
        ? {
            id: 'a-1', course_id: 'c-1', course_code: 'CS201', title: 'Linked lists', description: '', max_marks: 20,
            due_at: '2026-12-01T10:00:00Z', enrolled: 1, submitted: 0, late: 0, graded: 0, missing: 1, average_percentage: null,
            can_manage: true,
            submissions: [{ student_id: 'st-1', student_code: 'STU1001', full_name: 'Alex Morgan', status: 'not_submitted', submitted_at: null, is_late: false, marks_obtained: null, percentage: null, teacher_comments: '' }],
          }
        : {}
    renderApp('/assignments/a-1', signedInAs('teacher'))
    expect(await screen.findByRole('heading', { name: 'Linked lists' })).toBeInTheDocument()
    expect(screen.getAllByText('Missing')).toHaveLength(2) // summary label + the student's status
    await userEvent.click(screen.getByRole('button', { name: 'Record' }))
    const dialog = screen.getByRole('dialog')
    await userEvent.selectOptions(within(dialog).getByLabelText('Submission status'), 'graded')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Enter marks obtained')
    await userEvent.type(within(dialog).getByLabelText(/Marks obtained/), '25')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Marks must be between 0 and 20')
    await userEvent.clear(within(dialog).getByLabelText(/Marks obtained/))
    await userEvent.type(within(dialog).getByLabelText(/Marks obtained/), '15')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/assignments/a-1/submissions/st-1', {
        method: 'PUT',
        body: expect.objectContaining({ status: 'graded', marks_obtained: 15 }),
      }),
    )
  })
})

describe('examination results', () => {
  it('validates and saves marks', async () => {
    handler = (path) =>
      path === '/api/exams/e-1'
        ? {
            id: 'e-1', course_id: 'c-1', course_code: 'CS201', subject: 'Data Structures', name: 'Mid-term', max_marks: 50,
            exam_date: '2026-12-10', results_entered: 0, enrolled: 1, average_percentage: null, can_manage: true,
            results: [{ student_id: 'st-1', student_code: 'STU1001', full_name: 'Alex Morgan', marks_obtained: null, percentage: null, remarks: '' }],
          }
        : {}
    renderApp('/exams/e-1', signedInAs('teacher'))
    const marks = await screen.findByLabelText('Marks for Alex Morgan')
    await userEvent.type(marks, '60')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByText('Enter marks between 0 and 50')).toBeInTheDocument()
    await userEvent.clear(marks)
    await userEvent.type(marks, '42')
    await userEvent.type(screen.getByLabelText('Remarks for Alex Morgan'), 'Well done')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/exams/e-1/results/st-1', { method: 'PUT', body: { marks_obtained: 42, remarks: 'Well done' } }),
    )
  })
})

describe('course management', () => {
  it('asks for confirmation before deleting a course', async () => {
    handler = (path) => (path.startsWith('/api/courses') ? [course] : [])
    renderApp('/courses', signedInAs('admin'))
    await userEvent.click(await screen.findByRole('button', { name: 'Delete CS201' }))
    expect(screen.getByRole('dialog', { name: 'Delete course' })).toHaveTextContent('cannot be undone')
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith('/api/courses/c-1', { method: 'DELETE' }))
  })
})
