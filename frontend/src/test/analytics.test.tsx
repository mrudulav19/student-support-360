import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { emptyStudentDashboard, emptyTeachingDashboard, studentDashboard, teachingDashboard } from './analyticsFixtures'
import { renderApp, signedInAs } from './utils'

const apiFetch = vi.fn()
vi.mock('../lib/api', () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
  ApiError: class extends Error {},
}))

let responses: Record<string, unknown>

beforeEach(() => {
  responses = {
    '/api/analytics/me': studentDashboard,
    '/api/analytics/teaching': teachingDashboard,
    '/api/analytics/students/st-1': studentDashboard,
  }
  apiFetch.mockReset()
  apiFetch.mockImplementation((path: string) => {
    const base = path.split('?')[0]
    if (base in responses) return Promise.resolve(responses[base])
    if (path === '/api/students/st-1')
      return Promise.resolve({ id: 'st-1', full_name: 'Alex Morgan', student_code: 'STU1001', department: 'Computer Science' })
    return Promise.resolve([])
  })
})

describe('student dashboard', () => {
  it('shows the academic statistics, indicators and lists', async () => {
    renderApp('/student', signedInAs('student'))
    expect(await screen.findByText('53.1%')).toBeInTheDocument()
    expect(screen.getByText('Satisfactory')).toBeInTheDocument()
    const missing = screen.getByText('Past the deadline, not submitted').parentElement!
    expect(within(missing).getByText('3')).toBeInTheDocument()
    expect(screen.getByText('66.7%')).toBeInTheDocument()
    expect(screen.getByText('52.5%')).toBeInTheDocument()
    expect(screen.getByText('47.0%')).toBeInTheDocument()
    expect(screen.getByText('CS201 Assignment 4')).toBeInTheDocument()
    expect(screen.getByText('CS201 Assignment 2 was not submitted by the deadline')).toBeInTheDocument()
    for (const title of ['Assignment performance', 'Attendance trend', 'Examination performance', 'Overall academic progress'])
      expect(screen.getByRole('heading', { name: title })).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/analytics/me')
  })

  it('filters by semester and subject', async () => {
    const user = userEvent.setup()
    renderApp('/student', signedInAs('student'))
    await screen.findByText('53.1%')
    await user.selectOptions(screen.getByLabelText('Filter by semester'), 'term-1')
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith('/api/analytics/me?term_id=term-1'))
    const subject = screen.getByLabelText('Filter by subject')
    expect(within(subject).queryByText(/CS101/)).not.toBeInTheDocument() // belongs to another semester
    await user.selectOptions(subject, 'c-1')
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith('/api/analytics/me?term_id=term-1&course_id=c-1'))
    await user.click(screen.getByRole('button', { name: 'Clear filters' }))
    await waitFor(() => expect(apiFetch).toHaveBeenLastCalledWith('/api/analytics/me'))
  })

  it('offers a table view of each chart', async () => {
    const user = userEvent.setup()
    renderApp('/student', signedInAs('student'))
    await screen.findByText('53.1%')
    const card = screen.getByRole('region', { name: 'Attendance trend' })
    await user.click(within(card).getByRole('button', { name: 'Show table' }))
    const table = within(card).getByRole('table', { name: 'Attendance trend data' })
    expect(within(table).getByText('40.0%')).toBeInTheDocument()
  })

  it('shows empty states when there is no data', async () => {
    responses['/api/analytics/me'] = emptyStudentDashboard
    renderApp('/student', signedInAs('student'))
    expect(await screen.findByText('No upcoming deadlines')).toBeInTheDocument()
    expect(screen.getAllByText('No data yet').length).toBeGreaterThanOrEqual(4)
    expect(screen.getByText('No activity yet')).toBeInTheDocument()
  })
})

describe('teacher and administrator dashboards', () => {
  it('shows class statistics and the students requiring attention', async () => {
    const user = userEvent.setup()
    renderApp('/teacher', signedInAs('teacher'))
    expect(await screen.findByText('81.2%')).toBeInTheDocument()
    expect(screen.getByText('Assigned students')).toBeInTheDocument()
    expect(screen.getByText('68.4%')).toBeInTheDocument()
    expect(screen.getByText('63.0%')).toBeInTheDocument()
    expect(screen.getByText('3 missing assignments')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Alex Morgan' })).toHaveAttribute('href', '/warnings/students/st-1')
    expect(screen.getByText('Support Recommended')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Sam Patel' })).not.toBeInTheDocument()
    expect(screen.getByText('1 of 2 missing')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Show all 2 students' }))
    expect(screen.getByRole('link', { name: 'Sam Patel' })).toBeInTheDocument()
  })

  it('shows an empty state when a teacher has no students', async () => {
    responses['/api/analytics/teaching'] = emptyTeachingDashboard
    renderApp('/teacher', signedInAs('teacher'))
    expect(await screen.findByText('No students in the selected courses')).toBeInTheDocument()
  })

  it('gives administrators an analytics page across all courses', async () => {
    renderApp('/analytics', signedInAs('admin'))
    expect(await screen.findByRole('heading', { name: 'Academic analytics' })).toBeInTheDocument()
    expect(await screen.findByText('Active enrollments in the selected courses')).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/analytics/teaching')
  })

  it("lets staff open a student's dashboard", async () => {
    renderApp('/students/st-1/dashboard', signedInAs('teacher'))
    expect(await screen.findByRole('heading', { name: 'Alex Morgan: dashboard' })).toBeInTheDocument()
    expect(await screen.findByText('53.1%')).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/analytics/students/st-1')
  })

  it.each(['/analytics', '/students/st-2/dashboard'])('blocks students from %s', async (path) => {
    renderApp(path, signedInAs('student'))
    expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalledWith(expect.stringContaining('/api/analytics/students/'))
  })
})

describe('student check-in', () => {
  it('shows a gentle check-in without warning labels', async () => {
    responses['/api/warnings/me'] = {
      status: 'check_in',
      headline: 'A few things to look at',
      message: 'Here is where some extra attention could help.',
      focus: [{ area: 'attendance', text: 'Your attendance is 62%. Aim for at least 75%.' }],
      tips: ['Regular attendance makes it much easier to keep up.'],
      evaluated_at: '2026-12-21T10:00:00Z',
    }
    renderApp('/student', signedInAs('student'))
    const card = await screen.findByRole('region', { name: 'Your academic check-in' })
    expect(within(card).getByText(/Aim for at least 75%/)).toBeInTheDocument()
    expect(within(card).getByText(/Regular attendance/)).toBeInTheDocument()
    expect(screen.queryByText(/Support Recommended|Needs Attention/)).not.toBeInTheDocument()
  })

  it('tells a student on track that all is well', async () => {
    responses['/api/warnings/me'] = {
      status: 'on_track', headline: "You're on track", message: 'Keep it up!', focus: [], tips: [], evaluated_at: '2026-12-21T10:00:00Z',
    }
    renderApp('/student', signedInAs('student'))
    expect(await screen.findByText("You're on track")).toBeInTheDocument()
  })
})
