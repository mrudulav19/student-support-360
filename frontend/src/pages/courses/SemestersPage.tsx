import { useEffect, useState } from 'react'
import { CalendarRange, Pencil, Plus, Trash2 } from 'lucide-react'
import { StatusBadge, Table, Td } from '../../components/data'
import { ConfirmDialog, FormModal, SelectField } from '../../components/forms'
import { Alert, Button, EmptyState, PageHeader, Spinner, TextField } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDate, titleCase } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import { TERM_STATUSES, type Term, type TermStatus } from '../../types'

function TermModal({ open, term, onClose, onSaved }: { open: boolean; term?: Term; onClose: () => void; onSaved: () => void }) {
  const [values, setValues] = useState({ name: '', start_date: '', end_date: '', status: 'upcoming' as TermStatus })
  const [formError, setFormError] = useState<string | null>(null)
  const { run, busy, error, setError } = useAction()

  useEffect(() => {
    if (!open) return
    setFormError(null)
    setError(null)
    setValues(term ? { name: term.name, start_date: term.start_date, end_date: term.end_date, status: term.status } : { name: '', start_date: '', end_date: '', status: 'upcoming' })
  }, [open, term, setError])

  async function submit() {
    if (values.name.trim().length < 2) return setFormError('Enter a name, such as "Odd Semester 2026-27"')
    if (!values.start_date || !values.end_date) return setFormError('Enter start and end dates')
    if (values.end_date <= values.start_date) return setFormError('End date must be after the start date')
    setFormError(null)
    const body = { ...values, name: values.name.trim() }
    const saved = await run(() => apiFetch(term ? `/api/terms/${term.id}` : '/api/terms', { method: term ? 'PUT' : 'POST', body }))
    if (saved) {
      onSaved()
      onClose()
    }
  }

  return (
    <FormModal title={term ? 'Edit semester' : 'Add semester'} open={open} onClose={onClose} onSubmit={() => void submit()} saving={busy} error={formError ?? error}>
      <TextField id="t-name" label="Name" value={values.name} onChange={(e) => setValues((v) => ({ ...v, name: e.target.value }))} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="t-start" label="Start date" type="date" value={values.start_date} onChange={(e) => setValues((v) => ({ ...v, start_date: e.target.value }))} />
        <TextField id="t-end" label="End date" type="date" value={values.end_date} onChange={(e) => setValues((v) => ({ ...v, end_date: e.target.value }))} />
      </div>
      <SelectField id="t-status" label="Status" value={values.status} onChange={(e) => setValues((v) => ({ ...v, status: e.target.value as TermStatus }))}>
        {TERM_STATUSES.map((s) => (
          <option key={s} value={s}>
            {titleCase(s)}
          </option>
        ))}
      </SelectField>
    </FormModal>
  )
}

export function SemestersPage() {
  const { data, error, loading, reload } = useApi<Term[]>('/api/terms')
  const [editing, setEditing] = useState<Term | null | undefined>(undefined)
  const [deleting, setDeleting] = useState<Term | null>(null)
  const del = useAction()

  async function confirmDelete() {
    if (!deleting) return
    const ok = await del.run(() => apiFetch(`/api/terms/${deleting.id}`, { method: 'DELETE' }))
    if (ok !== undefined) {
      setDeleting(null)
      reload()
    }
  }

  return (
    <>
      <PageHeader
        title="Semesters"
        description="Academic semesters that courses run in"
        actions={
          <Button onClick={() => setEditing(null)}>
            <Plus className="h-4 w-4" aria-hidden /> Add semester
          </Button>
        }
      />
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <EmptyState icon={CalendarRange} title="No semesters yet" description="Add a semester, then assign courses to it." />}
      {data && data.length > 0 && (
        <Table head={['Name', 'Starts', 'Ends', 'Status', 'Courses', '']}>
          {data.map((t) => (
            <tr key={t.id}>
              <Td className="font-medium">{t.name}</Td>
              <Td>{formatDate(t.start_date)}</Td>
              <Td>{formatDate(t.end_date)}</Td>
              <Td>
                <StatusBadge status={t.status} />
              </Td>
              <Td>{t.course_count}</Td>
              <Td className="whitespace-nowrap text-right">
                <button type="button" className="rounded p-1.5 text-slate-500 hover:bg-slate-100" aria-label={`Edit ${t.name}`} onClick={() => setEditing(t)}>
                  <Pencil className="h-4 w-4" />
                </button>
                <button type="button" className="rounded p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700" aria-label={`Delete ${t.name}`} onClick={() => setDeleting(t)}>
                  <Trash2 className="h-4 w-4" />
                </button>
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <TermModal open={editing !== undefined} term={editing ?? undefined} onClose={() => setEditing(undefined)} onSaved={reload} />
      <ConfirmDialog
        open={deleting !== null}
        title="Delete semester"
        message={<>Delete <strong>{deleting?.name}</strong>? Its courses stay, without a semester.</>}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleting(null)}
        busy={del.busy}
        error={del.error}
      />
    </>
  )
}
