import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { emptyStudentDashboard, emptyTeachingDashboard } from './analyticsFixtures'
import { makeAuth, renderApp, signedInAs } from './utils'

const apiFetch = vi.fn()
vi.mock('../lib/api', () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
  ApiError: class extends Error {},
}))

beforeEach(() => {
  apiFetch.mockReset()
  apiFetch.mockImplementation((path: string) => {
    if (path === '/api/admin/stats')
      return Promise.resolve({ total_users: 6, admins: 1, teachers: 2, students: 3, courses: 2, enrollments: 3 })
    if (path === '/api/teacher/courses')
      return Promise.resolve([{ id: 'c1', code: 'CS101', title: 'Introduction to Programming', department: 'CS', semester: 1, credits: 4, enrolled_count: 2, teacher_name: null, enrollment_status: null }])
    if (path === '/api/student/courses') return Promise.resolve([])
    if (path.startsWith('/api/analytics/teaching')) return Promise.resolve(emptyTeachingDashboard)
    if (path.startsWith('/api/analytics/me')) return Promise.resolve(emptyStudentDashboard)
    return Promise.resolve([])
  })
})

describe('protected routes', () => {
  it.each(['/', '/admin', '/teacher', '/student', '/profile'])('redirects signed-out visitors from %s to login', async (path) => {
    renderApp(path, makeAuth())
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('shows a spinner while the session is loading', () => {
    renderApp('/admin', makeAuth({ status: 'loading' }))
    expect(screen.getByRole('status')).toHaveTextContent('Checking your session')
  })
})

describe('role-based dashboards', () => {
  it('sends each role from / to its own dashboard', async () => {
    const cases = [
      ['admin', 'Administrator dashboard'],
      ['teacher', 'Welcome, Demo'],
      ['student', 'Hello, Demo'],
    ] as const
    for (const [role, heading] of cases) {
      const { unmount } = renderApp('/', signedInAs(role))
      expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument()
      unmount()
    }
  })

  it('shows admin statistics from the API', async () => {
    renderApp('/admin', signedInAs('admin'))
    expect(await screen.findByText('Total users')).toBeInTheDocument()
    expect(screen.getByText('6')).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/admin/stats')
  })

  it.each([
    ['student', '/admin'],
    ['student', '/admin/users'],
    ['student', '/teacher'],
    ['teacher', '/admin'],
    ['teacher', '/student'],
    ['admin', '/student'],
  ] as const)('blocks a %s from %s', async (role, path) => {
    renderApp(path, signedInAs(role))
    expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalledWith('/api/admin/stats')
  })

  it('shows only the navigation for the signed-in role', async () => {
    renderApp('/student', signedInAs('student'))
    await screen.findByRole('heading', { name: /Hello/ })
    const nav = screen.getAllByRole('navigation', { name: 'Main' })[0]
    expect(nav).toHaveTextContent('Dashboard')
    expect(nav).toHaveTextContent('My profile')
    expect(nav).not.toHaveTextContent('Users & roles')
  })

  it('sends signed-in users away from the login page', async () => {
    renderApp('/login', signedInAs('teacher'))
    expect(await screen.findByRole('heading', { name: /Welcome, Demo/ })).toBeInTheDocument()
  })
})

describe('sign out', () => {
  it('calls signOut and returns to login', async () => {
    const auth = signedInAs('student')
    renderApp('/student', auth)
    await screen.findByRole('heading', { name: /Hello/ })
    await userEvent.click(screen.getAllByRole('button', { name: 'Sign out' })[0])
    await waitFor(() => expect(auth.signOut).toHaveBeenCalledOnce())
  })
})
