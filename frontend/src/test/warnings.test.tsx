import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Intervention, StudentWarningDetail, WarningList, WarningSettings } from '../types'
import { renderApp, signedInAs } from './utils'

const apiFetch = vi.fn()
vi.mock('../lib/api', () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
  ApiError: class extends Error {},
}))

const settings: WarningSettings = {
  attendance_threshold: 75, attendance_severe: 60, min_attendance_sessions: 5, recent_days: 14, repeated_absences: 3,
  missing_assignments: 2, missing_assignments_severe: 4, late_submissions: 3, assignment_benchmark: 50, exam_benchmark: 50,
  min_results: 2, decline_points: 10, needs_attention_score: 2, support_recommended_score: 6, support_min_areas: 2,
  updated_at: '2026-12-21T09:00:00Z', can_edit: false,
}
const indicators = [
  { code: 'low_attendance', area: 'attendance' as const, points: 2, reason: 'Attendance is 62%, below the configured threshold of 75% (31 present, 19 absent; leave not counted).' },
  { code: 'missing_assignments', area: 'assignments' as const, points: 3, reason: '4 assignments missing: not submitted by the deadline (serious level: 4 or more).' },
  { code: 'low_exam_average', area: 'exams' as const, points: 2, reason: 'Examination average is 48%, below the academic benchmark of 50% (2 results).' },
]
const metrics = {
  assignment_average: 55, marked_assignments: 5, missing_assignments: 4, late_submissions: 1, total_assignments: 9,
  attendance_percentage: 62, present: 31, absent: 19, recent_absences: 2, exam_average: 48, exams_taken: 2,
}
const list: WarningList = {
  counts: { on_track: 5, needs_attention: 3, support_recommended: 1 },
  filters: { terms: [], courses: [{ id: 'c-1', code: 'CS201', title: 'Data Structures', term_id: null }] },
  students: [{
    student_id: 'st-1', full_name: 'Alex Morgan', student_code: 'STU1003', course_codes: 'CS201', category: 'support_recommended',
    score: 7, indicators, metrics, evaluated_at: '2026-12-21T09:00:00Z', changed_at: '2026-12-20T09:00:00Z',
    acknowledged_at: null, acknowledged_by_name: null,
    interventions: { open_count: 1, latest_status: 'follow_up_scheduled', next_follow_up: '2026-12-28' },
  }],
}
const intervention: Intervention = {
  id: 'iv-1', student_id: 'st-1', student_name: 'Alex Morgan', student_code: 'STU1003', title: 'Supportive conversation',
  status: 'pending', follow_up_date: null, created_by_name: 'Taylor Rivera', created_at: '2026-12-20T10:00:00Z',
  updated_at: '2026-12-20T10:00:00Z', resolved_at: null,
  notes: [{ id: 'n-1', body: 'Booked a meeting.', status_change: 'pending', author_name: 'Taylor Rivera', created_at: '2026-12-20T10:00:00Z' }],
}
const detail: StudentWarningDetail = {
  student_id: 'st-1', full_name: 'Alex Morgan', student_code: 'STU1003', category: 'support_recommended', score: 7, indicators, metrics,
  suggested_actions: ['Arrange a supportive conversation with the student to understand their circumstances and identify appropriate academic assistance.'],
  evaluated_at: '2026-12-21T09:00:00Z', changed_at: '2026-12-20T09:00:00Z', acknowledged_at: null, acknowledged_by_name: null,
  history: [
    { id: 'h-2', category: 'support_recommended', previous_category: 'needs_attention', score: 7, indicators, created_at: '2026-12-20T09:00:00Z', acknowledged_at: null, acknowledged_by_name: null },
    { id: 'h-1', category: 'needs_attention', previous_category: null, score: 2, indicators: [indicators[0]], created_at: '2026-12-10T09:00:00Z', acknowledged_at: null, acknowledged_by_name: null },
  ],
  interventions: [intervention],
  settings,
}

let responses: Record<string, unknown>
beforeEach(() => {
  responses = {
    'GET /api/warnings': list,
    'GET /api/warnings/students/st-1': detail,
    'GET /api/warnings/settings': settings,
    'GET /api/interventions': [intervention],
    'POST /api/warnings/students/st-1/acknowledge': { ...detail, acknowledged_at: '2026-12-21T10:00:00Z', acknowledged_by_name: 'Taylor Rivera' },
    'POST /api/students/st-1/interventions': { ...intervention, id: 'iv-2', title: 'Check-in about attendance', notes: [] },
    'PATCH /api/interventions/iv-1': { ...intervention, status: 'in_progress' },
    'PUT /api/warnings/settings': { ...settings, attendance_threshold: 80, can_edit: true },
  }
  apiFetch.mockReset()
  apiFetch.mockImplementation((path: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${path.split('?')[0]}`
    return key in responses ? Promise.resolve(responses[key]) : Promise.resolve([])
  })
})

describe('early warnings', () => {
  it('lists flagged students with categories, exact reasons and intervention status', async () => {
    const user = userEvent.setup()
    renderApp('/warnings', signedInAs('teacher'))
    const row = (await screen.findByRole('link', { name: 'Alex Morgan' })).closest('li')!
    expect(within(row).getByText('Support Recommended')).toBeInTheDocument()
    expect(within(row).getByText(/below the configured threshold of 75%/)).toBeInTheDocument()
    expect(within(row).getByText(/4 assignments missing/)).toBeInTheDocument()
    expect(within(row).getByText(/Follow-up Scheduled/)).toBeInTheDocument()
    expect(screen.getByText(/not predictions that a student will drop out/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Support Recommended/ }))
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith('/api/warnings?category=support_recommended'))
    await user.selectOptions(screen.getByLabelText('Filter by course'), 'c-1')
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith('/api/warnings?category=support_recommended&course_id=c-1'))
  })

  it('explains a warning, suggests an action and lets a teacher acknowledge it', async () => {
    const user = userEvent.setup()
    renderApp('/warnings/students/st-1', signedInAs('teacher'))
    expect(await screen.findByRole('heading', { name: 'Alex Morgan' })).toBeInTheDocument()
    expect(screen.getByText(/Arrange a supportive conversation/)).toBeInTheDocument()
    expect(screen.getAllByText(/Examination average is 48%/).length).toBeGreaterThan(0)
    expect(screen.getByText(/from Needs Attention/)).toBeInTheDocument() // history
    await user.click(screen.getByRole('button', { name: /Acknowledge warning/ }))
    expect(await screen.findByText(/Acknowledged by Taylor Rivera/)).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/warnings/students/st-1/acknowledge', { method: 'POST' })
  })

  it('records an intervention and requires a date to schedule a follow-up', async () => {
    const user = userEvent.setup()
    renderApp('/warnings/students/st-1', signedInAs('teacher'))
    await user.click(await screen.findByRole('button', { name: /Record intervention/ }))
    const dialog = screen.getByRole('dialog')
    const title = within(dialog).getByLabelText('What is planned')
    await user.clear(title)
    await user.type(title, 'Check-in about attendance')
    await user.selectOptions(within(dialog).getByLabelText('Status'), 'follow_up_scheduled')
    await user.click(within(dialog).getByRole('button', { name: 'Save intervention' }))
    expect(within(dialog).getByText(/Choose a follow-up date/)).toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalledWith('/api/students/st-1/interventions', expect.anything())

    await user.type(within(dialog).getByLabelText('Follow-up date'), '2026-12-30')
    await user.type(within(dialog).getByLabelText('Note (optional)'), 'Talked after class.')
    await user.click(within(dialog).getByRole('button', { name: 'Save intervention' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/students/st-1/interventions', {
        method: 'POST',
        body: { title: 'Check-in about attendance', status: 'follow_up_scheduled', follow_up_date: '2026-12-30', note: 'Talked after class.' },
      }),
    )
    expect(await screen.findByRole('article', { name: 'Check-in about attendance' })).toBeInTheDocument()
  })

  it('updates an intervention status with a note', async () => {
    const user = userEvent.setup()
    renderApp('/interventions', signedInAs('teacher'))
    const card = await screen.findByRole('article', { name: 'Supportive conversation' })
    await user.selectOptions(within(card).getByLabelText('Status'), 'in_progress')
    await user.type(within(card).getByLabelText('Add a note'), 'Met today.')
    await user.click(within(card).getByRole('button', { name: 'Save update' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/interventions/iv-1', { method: 'PATCH', body: { status: 'in_progress', note: 'Met today.' } }),
    )
    expect(await within(screen.getByRole('article', { name: 'Supportive conversation' })).findByText('In Progress', { selector: 'span' })).toBeInTheDocument()
  })

  it('shows thresholds read-only to teachers and editable to administrators', async () => {
    const { unmount } = renderApp('/warnings/settings', signedInAs('teacher'))
    expect(await screen.findByText('Only administrators can change these thresholds.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Attendance threshold/)).toBeDisabled()
    unmount()

    responses['GET /api/warnings/settings'] = { ...settings, can_edit: true }
    const user = userEvent.setup()
    renderApp('/warnings/settings', signedInAs('admin'))
    const field = await screen.findByLabelText(/Attendance threshold/)
    await user.clear(field)
    await user.type(field, '80')
    await user.click(screen.getByRole('button', { name: 'Save thresholds' }))
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith('/api/warnings/settings', expect.objectContaining({ method: 'PUT', body: expect.objectContaining({ attendance_threshold: 80, exam_benchmark: 50 }) })),
    )
    expect(await screen.findByText(/Every student has been re-evaluated/)).toBeInTheDocument()
  })

  it.each(['/warnings', '/warnings/students/st-1', '/interventions', '/warnings/settings'])('blocks students from %s', async (path) => {
    renderApp(path, signedInAs('student'))
    expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalledWith(expect.stringContaining('/api/warnings'))
  })
})
