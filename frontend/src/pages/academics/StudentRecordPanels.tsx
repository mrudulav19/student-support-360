import { BookOpenCheck, CalendarCheck, ClipboardList } from 'lucide-react'
import { PercentBadge, StatusBadge, Table, Td } from '../../components/data'
import { Alert, Card, EmptyState, Spinner } from '../../components/ui'
import { formatDate, formatDateTime, formatMarks, formatPercent } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import type { StudentAssignment, StudentAttendance, StudentExamResult } from '../../types'

export function StudentAssignmentsPanel({ studentId }: { studentId: string }) {
  const { data, error, loading } = useApi<StudentAssignment[]>(`/api/students/${studentId}/assignments`)
  if (loading && !data) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data || data.length === 0)
    return <EmptyState icon={ClipboardList} title="No assignments yet" description="Assignments from enrolled courses appear here." />
  return (
    <Table head={['Assignment', 'Course', 'Deadline', 'Status', 'Marks', 'Teacher comments']}>
      {data.map((a) => (
        <tr key={a.id}>
          <Td className="font-medium">{a.title}</Td>
          <Td>
            <span className="text-xs font-semibold text-indigo-600">{a.course_code}</span>
          </Td>
          <Td className="whitespace-nowrap">{formatDateTime(a.due_at)}</Td>
          <Td>
            <div className="flex flex-wrap gap-1">
              {a.is_missing ? <StatusBadge status="missing" label="Missing" /> : <StatusBadge status={a.status} />}
              {a.status === 'graded' && a.is_late && <StatusBadge status="late" label="Late" />}
            </div>
          </Td>
          <Td className="whitespace-nowrap">
            {a.marks_obtained !== null ? (
              <>
                {formatMarks(a.marks_obtained)} / {formatMarks(a.max_marks)} <span className="text-slate-400">·</span> <PercentBadge value={a.percentage} />
              </>
            ) : (
              <span className="text-slate-400">— / {formatMarks(a.max_marks)}</span>
            )}
          </Td>
          <Td className="max-w-xs text-slate-600">{a.teacher_comments || '—'}</Td>
        </tr>
      ))}
    </Table>
  )
}

export function StudentAttendancePanel({ studentId }: { studentId: string }) {
  const { data, error, loading } = useApi<StudentAttendance>(`/api/students/${studentId}/attendance`)
  if (loading && !data) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data || data.records.length === 0)
    return <EmptyState icon={CalendarCheck} title="No attendance recorded yet" />
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <p className="text-sm text-slate-500">Overall attendance</p>
          <p className="mt-1 text-2xl font-semibold">
            <PercentBadge value={data.overall_percentage} />
          </p>
          <p className="mt-1 text-xs text-slate-500">Present ÷ (present + absent). Approved leave is not counted.</p>
        </Card>
        {data.courses.map((c) => (
          <Card key={c.course_id}>
            <p className="text-sm text-slate-500">
              <span className="font-semibold text-indigo-600">{c.course_code}</span> {c.course_title}
            </p>
            <p className="mt-1 text-2xl font-semibold">
              <PercentBadge value={c.percentage} />
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {c.present} present · {c.absent} absent · {c.leave} leave
            </p>
          </Card>
        ))}
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Attendance history</h3>
        <Table head={['Date', 'Course', 'Status', 'Remarks']}>
          {data.records.map((r) => (
            <tr key={`${r.date}-${r.course_id}`}>
              <Td className="whitespace-nowrap">{formatDate(r.date)}</Td>
              <Td className="text-xs font-semibold text-indigo-600">{r.course_code}</Td>
              <Td>
                <StatusBadge status={r.status} />
              </Td>
              <Td className="text-slate-600">{r.remarks || '—'}</Td>
            </tr>
          ))}
        </Table>
      </div>
    </div>
  )
}

export function StudentExamsPanel({ studentId }: { studentId: string }) {
  const { data, error, loading } = useApi<StudentExamResult[]>(`/api/students/${studentId}/exams`)
  if (loading && !data) return <Spinner />
  if (error) return <Alert tone="error">{error}</Alert>
  if (!data || data.length === 0) return <EmptyState icon={BookOpenCheck} title="No examinations yet" />
  return (
    <Table head={['Examination', 'Subject', 'Date', 'Marks', 'Percentage', 'Teacher remarks']}>
      {data.map((e) => (
        <tr key={e.exam_id}>
          <Td className="font-medium">{e.name}</Td>
          <Td>
            <span className="mr-1 text-xs font-semibold text-indigo-600">{e.course_code}</span>
            {e.subject}
          </Td>
          <Td className="whitespace-nowrap">{formatDate(e.exam_date)}</Td>
          <Td className="whitespace-nowrap">
            {e.marks_obtained !== null ? `${formatMarks(e.marks_obtained)} / ${formatMarks(e.max_marks)}` : <span className="text-slate-400">Not entered</span>}
          </Td>
          <Td>{e.percentage !== null ? <PercentBadge value={e.percentage} /> : formatPercent(null)}</Td>
          <Td className="max-w-xs text-slate-600">{e.remarks || '—'}</Td>
        </tr>
      ))}
    </Table>
  )
}
