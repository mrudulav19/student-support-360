import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Plus, Search, Users } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { StatusBadge, Table, Td } from '../../components/data'
import { Alert, Button, Card, EmptyState, PageHeader, Spinner } from '../../components/ui'
import { titleCase } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import { ACCOUNT_STATUSES, type StudentListItem } from '../../types'
import { StudentFormModal } from './StudentFormModal'

export function StudentDirectoryPage() {
  const { profile } = useAuth()
  const navigate = useNavigate()
  const isAdmin = profile?.role === 'admin'
  const [search, setSearch] = useState('')
  const [debounced, setDebounced] = useState('')
  const [department, setDepartment] = useState('')
  const [semester, setSemester] = useState('')
  const [status, setStatus] = useState('')
  const [adding, setAdding] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  const params = new URLSearchParams()
  if (debounced) params.set('search', debounced)
  if (department) params.set('department', department)
  if (semester) params.set('semester', semester)
  if (status) params.set('account_status', status)
  const query = params.toString()
  const { data, error, loading } = useApi<StudentListItem[]>(`/api/students${query ? `?${query}` : ''}`)
  const departments = useApi<StudentListItem[]>('/api/students').data
  const departmentOptions = [...new Set((departments ?? []).map((s) => s.department).filter(Boolean))].sort()

  return (
    <>
      <PageHeader
        title="Student directory"
        description={isAdmin ? 'All student records' : 'Students enrolled in your courses'}
        actions={
          isAdmin && (
            <Button onClick={() => setAdding(true)}>
              <Plus className="h-4 w-4" aria-hidden /> Add student
            </Button>
          )
        }
      />
      <Card className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="relative sm:col-span-2 lg:col-span-1">
          <span className="sr-only">Search students</span>
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Name, email or student ID"
            maxLength={100}
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <select aria-label="Department" value={department} onChange={(e) => setDepartment(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">All departments</option>
          {departmentOptions.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
        <select aria-label="Semester" value={semester} onChange={(e) => setSemester(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">All semesters</option>
          {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => (
            <option key={n} value={n}>
              Semester {n}
            </option>
          ))}
        </select>
        <select aria-label="Account status" value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">All statuses</option>
          {ACCOUNT_STATUSES.map((s) => (
            <option key={s} value={s}>
              {titleCase(s)}
            </option>
          ))}
        </select>
      </Card>

      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && (
        <EmptyState icon={Users} title="No students found" description={query ? 'Try different filters.' : isAdmin ? 'Add the first student record.' : 'No students are enrolled in your courses yet.'} />
      )}
      {data && data.length > 0 && (
        <>
          <p className="mb-2 text-sm text-slate-500">
            {data.length} student{data.length === 1 ? '' : 's'}
          </p>
          <Table head={['Student ID', 'Name', 'Course', 'Department', 'Semester', 'Year', 'Status']}>
            {data.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <Td className="font-mono text-xs">{s.student_code}</Td>
                <Td>
                  <Link to={`/students/${s.id}`} className="font-medium text-indigo-700 hover:underline">
                    {s.full_name || '—'}
                  </Link>
                  <p className="text-xs text-slate-500">{s.email}</p>
                </Td>
                <Td>{s.program || '—'}</Td>
                <Td>{s.department || '—'}</Td>
                <Td>{s.semester ?? '—'}</Td>
                <Td>{s.enrollment_year ?? '—'}</Td>
                <Td>
                  <StatusBadge status={s.account_status} />
                </Td>
              </tr>
            ))}
          </Table>
        </>
      )}
      <StudentFormModal open={adding} onClose={() => setAdding(false)} onSaved={(s) => navigate(`/students/${s.id}`)} />
    </>
  )
}
