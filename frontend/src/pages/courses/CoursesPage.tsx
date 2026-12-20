import { useState } from 'react'
import { Link } from 'react-router'
import { BookOpen, Pencil, Plus, Trash2 } from 'lucide-react'
import { useAuth } from '../../auth/context'
import { Table, Td } from '../../components/data'
import { ConfirmDialog } from '../../components/forms'
import { Alert, Button, Card, EmptyState, PageHeader, Spinner } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import type { Course, Term } from '../../types'
import { CourseFormModal } from './CourseFormModal'

export function CoursesPage() {
  const { profile } = useAuth()
  const isAdmin = profile?.role === 'admin'
  const [termId, setTermId] = useState('')
  const terms = useApi<Term[]>('/api/terms')
  const { data, error, loading, reload } = useApi<Course[]>(`/api/courses${termId ? `?term_id=${termId}` : ''}`)
  const [editing, setEditing] = useState<Course | null | undefined>(undefined)
  const [deleting, setDeleting] = useState<Course | null>(null)
  const del = useAction()

  async function confirmDelete() {
    if (!deleting) return
    const ok = await del.run(() => apiFetch(`/api/courses/${deleting.id}`, { method: 'DELETE' }))
    if (ok !== undefined) {
      setDeleting(null)
      reload()
    }
  }

  return (
    <>
      <PageHeader
        title="Courses"
        description={isAdmin ? 'Create courses, assign teachers and semesters' : 'Courses you teach'}
        actions={
          isAdmin && (
            <Button onClick={() => setEditing(null)}>
              <Plus className="h-4 w-4" aria-hidden /> Add course
            </Button>
          )
        }
      />
      <Card className="mb-4 sm:max-w-xs">
        <select aria-label="Filter by semester" value={termId} onChange={(e) => setTermId(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          <option value="">All semesters</option>
          {(terms.data ?? []).map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
      </Card>
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <EmptyState icon={BookOpen} title="No courses yet" description={isAdmin ? 'Add the first course.' : 'An administrator assigns courses to you.'} />}
      {data && data.length > 0 && (
        <Table head={['Code', 'Title', 'Department', 'Level', 'Credits', 'Semester', 'Teacher', 'Students', ...(isAdmin ? [''] : [])]}>
          {data.map((c) => (
            <tr key={c.id} className="hover:bg-slate-50">
              <Td className="font-semibold text-indigo-600">{c.code}</Td>
              <Td>
                <Link to={`/courses/${c.id}`} className="font-medium text-indigo-700 hover:underline">
                  {c.title}
                </Link>
              </Td>
              <Td>{c.department || '—'}</Td>
              <Td>{c.semester ?? '—'}</Td>
              <Td>{c.credits}</Td>
              <Td>{c.term_name ?? '—'}</Td>
              <Td>{c.teacher_name ?? <span className="text-amber-700">Not assigned</span>}</Td>
              <Td>{c.enrolled_count}</Td>
              {isAdmin && (
                <Td className="whitespace-nowrap text-right">
                  <button type="button" className="rounded p-1.5 text-slate-500 hover:bg-slate-100" aria-label={`Edit ${c.code}`} onClick={() => setEditing(c)}>
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button type="button" className="rounded p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700" aria-label={`Delete ${c.code}`} onClick={() => setDeleting(c)}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </Td>
              )}
            </tr>
          ))}
        </Table>
      )}
      <CourseFormModal open={editing !== undefined} course={editing ?? undefined} onClose={() => setEditing(undefined)} onSaved={reload} />
      <ConfirmDialog
        open={deleting !== null}
        title="Delete course"
        message={
          <>
            Delete <strong>{deleting?.code}</strong>? Its enrollments, assignments, submissions, attendance and examination results are deleted too.
            This cannot be undone.
          </>
        }
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleting(null)}
        busy={del.busy}
        error={del.error}
      />
    </>
  )
}
