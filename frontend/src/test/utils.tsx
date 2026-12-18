import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'
import { AppRoutes } from '../AppRoutes'
import { AuthContext, type AuthContextValue } from '../auth/context'
import type { Me, Role } from '../types'

export function makeProfile(role: Role, overrides: Partial<Me> = {}): Me {
  return {
    id: `${role}-id`,
    email: `${role}@demo.ss360.test`,
    full_name: `Demo ${role}`,
    role,
    created_at: '2026-01-10T00:00:00Z',
    student:
      role === 'student'
        ? { id: 's1', student_code: 'STU1000', department: 'Computer Science', semester: 3, enrollment_year: 2025, account_status: 'active' }
        : null,
    teacher: role === 'teacher' ? { id: 't1', employee_code: 'TCH100', department: 'Computer Science', designation: 'Lecturer' } : null,
    ...overrides,
  }
}

export function makeAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return {
    status: 'signedOut',
    session: null,
    profile: null,
    error: null,
    signIn: vi.fn().mockResolvedValue(undefined),
    signUp: vi.fn().mockResolvedValue({ needsEmailConfirmation: true }),
    signOut: vi.fn().mockResolvedValue(undefined),
    refreshProfile: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  }
}

export function signedInAs(role: Role, overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  return makeAuth({ status: 'signedIn', profile: makeProfile(role), ...overrides })
}

export function renderApp(path: string, auth: AuthContextValue) {
  return render(
    <AuthContext.Provider value={auth}>
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}
