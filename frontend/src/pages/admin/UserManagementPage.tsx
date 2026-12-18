import { useEffect, useState } from 'react'
import { Search, Users } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { Alert, Button, Card, EmptyState, PageHeader, RoleBadge, Spinner } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { useApi } from '../../lib/useApi'
import { ROLE_LABELS, ROLES, type Profile, type Role } from '../../types'

export function UserManagementPage() {
  const { profile: me } = useAuth()
  const [search, setSearch] = useState('')
  const [debounced, setDebounced] = useState('')
  const [roleFilter, setRoleFilter] = useState<Role | ''>('')
  const [pending, setPending] = useState<Record<string, Role>>({})
  const [savingId, setSavingId] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null)

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  const params = new URLSearchParams()
  if (roleFilter) params.set('role', roleFilter)
  if (debounced) params.set('search', debounced)
  const query = params.toString()
  const { data: users, error, loading, setData } = useApi<Profile[]>(`/api/admin/users${query ? `?${query}` : ''}`)

  async function saveRole(user: Profile) {
    const role = pending[user.id]
    if (!role || role === user.role) return
    setSavingId(user.id)
    setNotice(null)
    try {
      const updated = await apiFetch<Profile>(`/api/admin/users/${user.id}/role`, { method: 'PATCH', body: { role } })
      setData((list) => (list ? list.map((u) => (u.id === updated.id ? updated : u)) : list))
      setPending((current) => {
        const next = { ...current }
        delete next[user.id]
        return next
      })
      setNotice({ tone: 'success', text: `${updated.full_name || updated.email} is now ${ROLE_LABELS[updated.role]}.` })
    } catch (err) {
      setNotice({ tone: 'error', text: err instanceof Error ? err.message : 'Could not update role' })
    } finally {
      setSavingId(null)
    }
  }

  return (
    <>
      <PageHeader title="Users & roles" description="Search accounts and assign roles" />
      <Card className="mb-4 flex flex-col gap-3 sm:flex-row">
        <label className="relative flex-1">
          <span className="sr-only">Search users</span>
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name or email"
            maxLength={100}
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <label className="sm:w-48">
          <span className="sr-only">Filter by role</span>
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value as Role | '')}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All roles</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {ROLE_LABELS[r]}
              </option>
            ))}
          </select>
        </label>
      </Card>

      {notice && (
        <div className="mb-4">
          <Alert tone={notice.tone}>{notice.text}</Alert>
        </div>
      )}
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !users && <Spinner />}
      {users && users.length === 0 && <EmptyState icon={Users} title="No users found" description="Try a different search or role filter." />}
      {users && users.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Current role</th>
                <th className="px-4 py-3">Change role</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((user) => {
                const isSelf = user.id === me?.id
                const selected = pending[user.id] ?? user.role
                return (
                  <tr key={user.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{user.full_name || '—'}</td>
                    <td className="px-4 py-3 text-slate-600">{user.email}</td>
                    <td className="px-4 py-3">
                      <RoleBadge role={user.role} />
                    </td>
                    <td className="px-4 py-3">
                      {isSelf ? (
                        <span className="text-xs text-slate-500">You cannot change your own role</span>
                      ) : (
                        <div className="flex items-center gap-2">
                          <select
                            aria-label={`Role for ${user.email}`}
                            value={selected}
                            onChange={(e) => setPending((p) => ({ ...p, [user.id]: e.target.value as Role }))}
                            className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
                          >
                            {ROLES.map((r) => (
                              <option key={r} value={r}>
                                {ROLE_LABELS[r]}
                              </option>
                            ))}
                          </select>
                          <Button
                            variant="secondary"
                            className="px-3 py-1.5"
                            disabled={selected === user.role}
                            loading={savingId === user.id}
                            onClick={() => void saveRole(user)}
                          >
                            Save
                          </Button>
                        </div>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
