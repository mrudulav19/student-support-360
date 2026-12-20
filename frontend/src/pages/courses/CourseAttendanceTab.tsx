import { useEffect, useState } from 'react'
import { CalendarCheck, CheckCheck } from 'lucide-react'
import { PercentBadge, Table, Td } from '../../components/data'
import { ConfirmDialog } from '../../components/forms'
import { Alert, Button, Card, EmptyState, Spinner } from '../../components/ui'
import { apiFetch } from '../../lib/api'
import { formatDate, todayIso } from '../../lib/format'
import { useAction } from '../../lib/useAction'
import { useApi } from '../../lib/useApi'
import { ATTENDANCE_STATUSES, type AttendanceSheet, type AttendanceStatus, type CourseAttendance } from '../../types'

const LABELS: Record<AttendanceStatus, string> = { present: 'Present', absent: 'Absent', leave: 'Leave' }
const ACTIVE: Record<AttendanceStatus, string> = {
  present: 'bg-emerald-600 text-white border-emerald-600',
  absent: 'bg-rose-600 text-white border-rose-600',
  leave: 'bg-amber-500 text-white border-amber-500',
}

interface Entry {
  status: AttendanceStatus | null
  remarks: string
}

export function CourseAttendanceTab({ courseId }: { courseId: string }) {
  const [date, setDate] = useState(todayIso())
  const sheet = useApi<AttendanceSheet>(`/api/courses/${courseId}/attendance?date=${date}`)
  const summary = useApi<CourseAttendance>(`/api/courses/${courseId}/attendance/summary`)
  const [entries, setEntries] = useState<Record<string, Entry>>({})
  const [message, setMessage] = useState<string | null>(null)
  const [clearing, setClearing] = useState(false)
  const save = useAction()
  const clear = useAction()

  useEffect(() => {
    if (sheet.data) {
      setEntries(Object.fromEntries(sheet.data.rows.map((r) => [r.student_id, { status: r.status, remarks: r.remarks }])))
    }
  }, [sheet.data])

  const rows = sheet.data?.rows ?? []
  const recordedAlready = rows.some((r) => r.status !== null)
  const unmarked = rows.filter((r) => !entries[r.student_id]?.status).length

  function setEntry(id: string, patch: Partial<Entry>) {
    setMessage(null)
    setEntries((cur) => ({ ...cur, [id]: { ...(cur[id] ?? { status: null, remarks: '' }), ...patch } }))
  }

  async function onSave() {
    const records = rows
      .filter((r) => entries[r.student_id]?.status)
      .map((r) => ({ student_id: r.student_id, status: entries[r.student_id].status, remarks: entries[r.student_id].remarks.trim() }))
    if (records.length === 0) {
      save.setError('Mark at least one student')
      return
    }
    const saved = await save.run(() => apiFetch<AttendanceSheet>(`/api/courses/${courseId}/attendance`, { method: 'PUT', body: { date, records } }))
    if (saved) {
      sheet.setData(saved)
      summary.reload()
      setMessage(`Attendance saved for ${formatDate(date)}.`)
    }
  }

  async function onClear() {
    const cleared = await clear.run(() => apiFetch<AttendanceSheet>(`/api/courses/${courseId}/attendance?date=${date}`, { method: 'DELETE' }))
    if (cleared) {
      sheet.setData(cleared)
      summary.reload()
      setClearing(false)
      setMessage(`Attendance cleared for ${formatDate(date)}.`)
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <label htmlFor="att-date" className="block text-sm font-medium text-slate-700">
              Date
            </label>
            <input
              id="att-date"
              type="date"
              value={date}
              max={todayIso()}
              onChange={(e) => {
                setMessage(null)
                if (e.target.value) setDate(e.target.value)
              }}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" disabled={rows.length === 0} onClick={() => rows.forEach((r) => setEntry(r.student_id, { status: 'present' }))}>
              <CheckCheck className="h-4 w-4" aria-hidden /> Mark all present
            </Button>
            {recordedAlready && (
              <Button variant="secondary" onClick={() => setClearing(true)}>
                Clear this day
              </Button>
            )}
            <Button loading={save.busy} disabled={rows.length === 0} onClick={() => void onSave()}>
              Save attendance
            </Button>
          </div>
        </div>
        {message && (
          <div className="mb-3">
            <Alert tone="success">{message}</Alert>
          </div>
        )}
        {save.error && (
          <div className="mb-3">
            <Alert tone="error">{save.error}</Alert>
          </div>
        )}
        {sheet.error && <Alert tone="error">{sheet.error}</Alert>}
        {sheet.loading && !sheet.data && <Spinner />}
        {sheet.data && rows.length === 0 && <EmptyState icon={CalendarCheck} title="No students enrolled" />}
        {rows.length > 0 && (
          <>
            {unmarked > 0 && <p className="mb-2 text-xs text-slate-500">{unmarked} student(s) not marked for this date. Unmarked students are not saved.</p>}
            <Table head={['Student', 'Status', 'Remarks']}>
              {rows.map((r) => {
                const entry = entries[r.student_id] ?? { status: null, remarks: '' }
                return (
                  <tr key={r.student_id}>
                    <Td>
                      <p className="font-medium">{r.full_name}</p>
                      <p className="font-mono text-xs text-slate-500">{r.student_code}</p>
                    </Td>
                    <Td>
                      <div role="radiogroup" aria-label={`Attendance for ${r.full_name}`} className="flex gap-1">
                        {ATTENDANCE_STATUSES.map((s) => (
                          <button
                            key={s}
                            type="button"
                            role="radio"
                            aria-checked={entry.status === s}
                            onClick={() => setEntry(r.student_id, { status: s })}
                            className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                              entry.status === s ? ACTIVE[s] : 'border-slate-300 bg-white text-slate-600 hover:bg-slate-50'
                            }`}
                          >
                            {LABELS[s]}
                          </button>
                        ))}
                      </div>
                    </Td>
                    <Td>
                      <input
                        aria-label={`Remarks for ${r.full_name}`}
                        value={entry.remarks}
                        maxLength={500}
                        onChange={(e) => setEntry(r.student_id, { remarks: e.target.value })}
                        className="w-full min-w-40 rounded-lg border border-slate-300 px-2 py-1 text-sm"
                      />
                    </Td>
                  </tr>
                )
              })}
            </Table>
          </>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <h3 className="mb-2 text-sm font-semibold text-slate-700">Attendance percentage by student</h3>
          {summary.error && <Alert tone="error">{summary.error}</Alert>}
          {summary.data && (
            <Table head={['Student', 'Present', 'Absent', 'Leave', 'Attendance']}>
              {summary.data.students.map((s) => (
                <tr key={s.student_id}>
                  <Td className="font-medium">{s.full_name}</Td>
                  <Td>{s.present}</Td>
                  <Td>{s.absent}</Td>
                  <Td>{s.leave}</Td>
                  <Td>
                    <PercentBadge value={s.percentage} />
                  </Td>
                </tr>
              ))}
            </Table>
          )}
          <p className="mt-2 text-xs text-slate-500">Attendance = present ÷ (present + absent). Approved leave is not counted against the student.</p>
        </div>
        <div>
          <h3 className="mb-2 text-sm font-semibold text-slate-700">History</h3>
          {summary.data && summary.data.history.length === 0 && <p className="text-sm text-slate-500">No days recorded yet.</p>}
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {(summary.data?.history ?? []).map((d) => (
              <li key={d.date}>
                <button
                  type="button"
                  onClick={() => {
                    setMessage(null)
                    setDate(d.date)
                  }}
                  className={`flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-slate-50 ${d.date === date ? 'bg-indigo-50' : ''}`}
                >
                  <span className="font-medium">{formatDate(d.date)}</span>
                  <span className="text-xs text-slate-500">
                    <span className="text-emerald-700">{d.present} P</span> · <span className="text-rose-700">{d.absent} A</span> · <span className="text-amber-700">{d.leave} L</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <ConfirmDialog
        open={clearing}
        title="Clear attendance"
        confirmLabel="Clear"
        message={<>Delete all attendance recorded for {formatDate(date)} in this course?</>}
        onConfirm={() => void onClear()}
        onClose={() => setClearing(false)}
        busy={clear.busy}
        error={clear.error}
      />
    </div>
  )
}
