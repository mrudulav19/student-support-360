import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../auth/context'
import { Alert, Button, TextField } from '../components/ui'
import { validateEmail, validateFullName, validatePassword } from '../lib/validation'
import { AuthShell } from './AuthShell'

type Field = 'fullName' | 'email' | 'password' | 'confirm'

export function SignupPage() {
  const { signUp } = useAuth()
  const [values, setValues] = useState<Record<Field, string>>({ fullName: '', email: '', password: '', confirm: '' })
  const [errors, setErrors] = useState<Partial<Record<Field, string | null>>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [confirmationSentTo, setConfirmationSentTo] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const set = (field: Field) => (e: React.ChangeEvent<HTMLInputElement>) => setValues((v) => ({ ...v, [field]: e.target.value }))

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    const next = {
      fullName: validateFullName(values.fullName),
      email: validateEmail(values.email),
      password: validatePassword(values.password),
      confirm: values.confirm === values.password ? null : 'Passwords do not match',
    }
    setErrors(next)
    if (Object.values(next).some(Boolean)) return
    setSubmitting(true)
    setFormError(null)
    try {
      const result = await signUp(values.fullName.trim(), values.email.trim(), values.password)
      if (result.needsEmailConfirmation) setConfirmationSentTo(values.email.trim())
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Sign up failed')
    } finally {
      setSubmitting(false)
    }
  }

  const footer = (
    <>
      Already have an account?{' '}
      <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-700">
        Sign in
      </Link>
    </>
  )

  if (confirmationSentTo) {
    return (
      <AuthShell title="Check your email" subtitle="One more step to finish signing up" footer={footer}>
        <Alert tone="success" title="Confirmation email sent">
          We sent a link to <strong>{confirmationSentTo}</strong>. Open it to confirm your account, then sign in.
        </Alert>
      </AuthShell>
    )
  }

  return (
    <AuthShell title="Create your account" subtitle="New accounts start as student accounts. An administrator assigns staff roles." footer={footer}>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {formError && <Alert tone="error">{formError}</Alert>}
        <TextField id="fullName" label="Full name" autoComplete="name" value={values.fullName} onChange={set('fullName')} error={errors.fullName} />
        <TextField id="email" label="Email" type="email" autoComplete="email" value={values.email} onChange={set('email')} error={errors.email} />
        <TextField id="password" label="Password" type="password" autoComplete="new-password" value={values.password} onChange={set('password')} error={errors.password} />
        <TextField id="confirm" label="Confirm password" type="password" autoComplete="new-password" value={values.confirm} onChange={set('confirm')} error={errors.confirm} />
        <Button type="submit" className="w-full" loading={submitting}>
          Create account
        </Button>
      </form>
    </AuthShell>
  )
}
