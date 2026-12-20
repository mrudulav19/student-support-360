import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import { Trash2, UserPlus, Users } from 'lucide-react'
import { StatusBadge, Table, Td } from '../../components/data'
import { ConfirmDialog, Modal } from '../../components/forms'
import { Alert, Button, EmptyState, Spinner } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import type { RosterStudent, StudentListItem } from '../../types'

function EnrollModal({ open, courseId, enrolled, onClose, onDone }: { open: boolean; courseId: string; enrolled: Set<string>; onClose: () => void; onDone: () => void }) {
  const { data: students, error: loadError } = useApi<StudentListItem[]>(open ? '/api/students?account_status=active' : null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [filter, setFilter] = useState('')
  const { run, busy, error } = useAction()
  const available = useMemo(
    () =>
      (students ?? []).filter(
        (s) => !enrolled.has(s.id) && `${s.full_name} ${s.student_code} ${s.email ?? ''}`.toLowerCase().includes(filter.toLowerCase()),
      ),
    [students, enrolled, filter],
  )

  function toggle(id: string) {
    setSelected((cur) => {
      const next = new Set(cur)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  async function submit() {
    const done = await run(() => apiFetch(`/api/courses/${courseId}/enrollments`, { method: 'POST', body: { student_ids: [...selected] } }))
    if (done) {
      setSelected(new Set())
      onDone()
      onClose()
    }
  }

  return (
    <Modal
      title="Enroll students"
      open={open}
      onClose={onClose}
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={selected.size === 0} loading={busy} onClick={() => void submit()}>
            Enroll {selected.size || ''} student{selected.size === 1 ? '' : 's'}
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        {(error || loadError) && <Alert tone="error">{error ?? loadError}</Alert>}
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter by name, ID or email"
          aria-label="Filter students"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        {!students && !loadError && <Spinner />}
        {students && available.length === 0 && <p className="text-sm text-slate-500">No other active students match.</p>}
        <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto rounded-lg border border-slate-200">
          {available.map((s) => (
            <li key={s.id}>
              <label className="flex cursor-pointer items-center gap-3 px-3 py-2 hover:bg-slate-50">
                <input type="checkbox" checked={selected.has(s.id)} onChange={() => toggle(s.id)} className="h-4 w-4 rounded border-slate-300" />
                <span className="font-mono text-xs text-slate-500">{s.student_code}</span>
                <span className="text-sm font-medium">{s.full_name}</span>
                <span className="text-xs text-slate-500">{s.department}</span>
              </label>
            </li>
          ))}
        </ul>
      </div>
    </Modal>
  )
}

export function CourseStudentsTab({ courseId, isAdmin, onChanged }: { courseId: string; isAdmin: boolean; onChanged: () => void }) {
  const { data, error, loading, reload } = useApi<RosterStudent[]>(`/api/courses/${courseId}/students`)
  const [enrolling, setEnrolling] = useState(false)
  const [removing, setRemoving] = useState<RosterStudent | null>(null)
  const remove = useAction()

  async function confirmRemove() {
    if (!removing) return
    const ok = await remove.run(() => apiFetch(`/api/courses/${courseId}/enrollments/${removing.student_id}`, { method: 'DELETE' }))
    if (ok !== undefined) {
      setRemoving(null)
      reload()
      onChanged()
    }
  }

  return (
    <>
      {isAdmin && (
        <div className="mb-4 flex justify-end">
          <Button onClick={() => setEnrolling(true)}>
            <UserPlus className="h-4 w-4" aria-hidden /> Enroll students
          </Button>
        </div>
      )}
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <EmptyState icon={Users} title="No students enrolled yet" />}
      {data && data.length > 0 && (
        <Table head={['Student ID', 'Name', 'Email', 'Semester', 'Status', ...(isAdmin ? [''] : [])]}>
          {data.map((s) => (
            <tr key={s.student_id}>
              <Td className="font-mono text-xs">{s.student_code}</Td>
              <Td>
                <Link to={`/students/${s.student_id}`} className="font-medium text-indigo-700 hover:underline">
                  {s.full_name}
                </Link>
              </Td>
              <Td className="text-slate-600">{s.email ?? '—'}</Td>
              <Td>{s.semester ?? '—'}</Td>
              <Td>
                <StatusBadge status={s.account_status} />
              </Td>
              {isAdmin && (
                <Td className="text-right">
                  <button type="button" className="rounded p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700" aria-label={`Remove ${s.full_name}`} onClick={() => setRemoving(s)}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </Td>
              )}
            </tr>
          ))}
        </Table>
      )}
      <EnrollModal
        open={enrolling}
        courseId={courseId}
        enrolled={new Set((data ?? []).map((s) => s.student_id))}
        onClose={() => setEnrolling(false)}
        onDone={() => {
          reload()
          onChanged()
        }}
      />
      <ConfirmDialog
        open={removing !== null}
        title="Remove from course"
        confirmLabel="Remove"
        message={<>Remove <strong>{removing?.full_name}</strong> from this course? Their recorded marks and attendance are kept but no longer counted.</>}
        onConfirm={() => void confirmRemove()}
        onClose={() => setRemoving(null)}
        busy={remove.busy}
        error={remove.error}
      />
    </>
  )
}
