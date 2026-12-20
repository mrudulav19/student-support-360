import { useState } from 'react'
import { Link } from 'react-router'
import { ClipboardList, Plus } from 'lucide-react'
import { PercentBadge, Table, Td } from '../../components/data'
import { Alert, Button, EmptyState, Spinner } from '../../components/ui'
import { formatDateTime, formatMarks } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import type { Assignment } from '../../types'
import { AssignmentFormModal } from '../academics/AssignmentFormModal'

export function CourseAssignmentsTab({ courseId }: { courseId: string }) {
  const { data, error, loading, reload } = useApi<Assignment[]>(`/api/courses/${courseId}/assignments`)
  const [creating, setCreating] = useState(false)
  return (
    <>
      <div className="mb-4 flex justify-end">
        <Button onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" aria-hidden /> New assignment
        </Button>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <EmptyState icon={ClipboardList} title="No assignments yet" />}
      {data && data.length > 0 && (
        <Table head={['Assignment', 'Deadline', 'Max marks', 'Submitted', 'Late', 'Graded', 'Missing', 'Average']}>
          {data.map((a) => (
            <tr key={a.id} className="hover:bg-slate-50">
              <Td>
                <Link to={`/assignments/${a.id}`} className="font-medium text-indigo-700 hover:underline">
                  {a.title}
                </Link>
              </Td>
              <Td className="whitespace-nowrap">{formatDateTime(a.due_at)}</Td>
              <Td>{formatMarks(a.max_marks)}</Td>
              <Td>
                {a.submitted} / {a.enrolled}
              </Td>
              <Td>{a.late}</Td>
              <Td>{a.graded}</Td>
              <Td className={a.missing ? 'font-medium text-rose-700' : ''}>{a.missing}</Td>
              <Td>
                <PercentBadge value={a.average_percentage} />
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <AssignmentFormModal open={creating} courseId={courseId} onClose={() => setCreating(false)} onSaved={reload} />
    </>
  )
}
