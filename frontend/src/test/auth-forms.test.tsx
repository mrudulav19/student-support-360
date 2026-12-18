import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { makeAuth, renderApp } from './utils'

vi.mock('../lib/api', () => ({ apiFetch: vi.fn(), ApiError: class extends Error {} }))

describe('login form', () => {
  it('validates before calling Supabase', async () => {
    const auth = makeAuth()
    renderApp('/login', auth)
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(screen.getByText('Email is required')).toBeInTheDocument()
    expect(screen.getByText('Password is required')).toBeInTheDocument()
    expect(auth.signIn).not.toHaveBeenCalled()
  })

  it('signs in with trimmed email', async () => {
    const auth = makeAuth()
    renderApp('/login', auth)
    await userEvent.type(screen.getByLabelText('Email'), '  alex@demo.ss360.test ')
    await userEvent.type(screen.getByLabelText('Password'), 'Secret123')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(auth.signIn).toHaveBeenCalledWith('alex@demo.ss360.test', 'Secret123')
  })

  it('shows the Supabase error message', async () => {
    const auth = makeAuth({ signIn: vi.fn().mockRejectedValue(new Error('Invalid login credentials')) })
    renderApp('/login', auth)
    await userEvent.type(screen.getByLabelText('Email'), 'alex@demo.ss360.test')
    await userEvent.type(screen.getByLabelText('Password'), 'wrong')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid login credentials')
  })
})

describe('signup form', () => {
  async function fill(password: string, confirm: string) {
    await userEvent.type(screen.getByLabelText('Full name'), 'Alex Morgan')
    await userEvent.type(screen.getByLabelText('Email'), 'alex@demo.ss360.test')
    await userEvent.type(screen.getByLabelText('Password'), password)
    await userEvent.type(screen.getByLabelText('Confirm password'), confirm)
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  }

  it('rejects weak and mismatched passwords', async () => {
    const auth = makeAuth()
    renderApp('/signup', auth)
    await fill('short', 'other')
    expect(screen.getByText('Use at least 8 characters')).toBeInTheDocument()
    expect(screen.getByText('Passwords do not match')).toBeInTheDocument()
    expect(auth.signUp).not.toHaveBeenCalled()
  })

  it('registers and asks the user to confirm their email', async () => {
    const auth = makeAuth()
    renderApp('/signup', auth)
    await fill('Secret123', 'Secret123')
    expect(auth.signUp).toHaveBeenCalledWith('Alex Morgan', 'alex@demo.ss360.test', 'Secret123')
    expect(await screen.findByRole('heading', { name: 'Check your email' })).toBeInTheDocument()
  })
})
