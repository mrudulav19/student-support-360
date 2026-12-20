import { useState } from 'react'
import { Link } from 'react-router'
import { GraduationCap, Plus } from 'lucide-react'
import { PercentBadge, Table, Td } from '../../components/data'
import { Alert, Button, EmptyState, Spinner } from '../../components/ui'
import { formatDate, formatMarks } from '../../lib/format'
import { useApi } from '../../lib/useApi'
import type { Exam } from '../../types'
import { ExamFormModal } from '../academics/ExamFormModal'

export function CourseExamsTab({ courseId }: { courseId: string }) {
  const { data, error, loading, reload } = useApi<Exam[]>(`/api/courses/${courseId}/exams`)
  const [creating, setCreating] = useState(false)
  return (
    <>
      <div className="mb-4 flex justify-end">
        <Button onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" aria-hidden /> New examination
        </Button>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <EmptyState icon={GraduationCap} title="No examinations yet" />}
      {data && data.length > 0 && (
        <Table head={['Examination', 'Date', 'Max marks', 'Results entered', 'Average']}>
          {data.map((e) => (
            <tr key={e.id} className="hover:bg-slate-50">
              <Td>
                <Link to={`/exams/${e.id}`} className="font-medium text-indigo-700 hover:underline">
                  {e.name}
                </Link>
              </Td>
              <Td>{formatDate(e.exam_date)}</Td>
              <Td>{formatMarks(e.max_marks)}</Td>
              <Td>
                {e.results_entered} / {e.enrolled}
              </Td>
              <Td>
                <PercentBadge value={e.average_percentage} />
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <ExamFormModal open={creating} courseId={courseId} onClose={() => setCreating(false)} onSaved={reload} />
    </>
  )
}
