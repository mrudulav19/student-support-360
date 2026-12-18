import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth/context'
import { Alert, Button, Card, PageHeader, RoleBadge, TextField } from '../components/ui'
import { apiFetch } from '../lib/api'
import { validateFullName } from '../lib/validation'
import type { Me } from '../types'

function Detail({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{value || '—'}</dd>
    </div>
  )
}

export function ProfilePage() {
  const { profile, refreshProfile } = useAuth()
  const [fullName, setFullName] = useState(profile?.full_name ?? '')
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  if (!profile) return null

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    const invalid = validateFullName(fullName)
    setError(invalid)
    setMessage(null)
    if (invalid) return
    setSaving(true)
    try {
      await apiFetch<Me>('/api/me', { method: 'PATCH', body: { full_name: fullName.trim() } })
      await refreshProfile()
      setMessage('Profile saved')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader title="My profile" description="Your account details" />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 font-semibold">Account</h2>
          <dl className="grid grid-cols-2 gap-4">
            <Detail label="Email" value={profile.email} />
            <Detail label="Role" value={<RoleBadge role={profile.role} />} />
            {profile.student && (
              <>
                <Detail label="Student ID" value={profile.student.student_code} />
                <Detail label="Account status" value={<span className="capitalize">{profile.student.account_status}</span>} />
                <Detail label="Department" value={profile.student.department} />
                <Detail label="Semester" value={profile.student.semester} />
                <Detail label="Enrollment year" value={profile.student.enrollment_year} />
              </>
            )}
            {profile.teacher && (
              <>
                <Detail label="Employee ID" value={profile.teacher.employee_code} />
                <Detail label="Department" value={profile.teacher.department} />
                <Detail label="Designation" value={profile.teacher.designation} />
              </>
            )}
            <Detail label="Member since" value={new Date(profile.created_at).toLocaleDateString()} />
          </dl>
        </Card>
        <Card>
          <h2 className="mb-4 font-semibold">Edit name</h2>
          <form onSubmit={onSubmit} className="space-y-4" noValidate>
            {message && <Alert tone="success">{message}</Alert>}
            <TextField id="profile-name" label="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} error={error} />
            <Button type="submit" loading={saving}>
              Save changes
            </Button>
          </form>
        </Card>
      </div>
    </>
  )
}
