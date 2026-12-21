import { useState } from 'react'
import { Link } from 'react-router'
import { HeartHandshake } from 'lucide-react'
import { Alert, Card, EmptyState, PageHeader, Spinner } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { Intervention, InterventionStatus } from '../../types'
import { STATUS_LABELS } from './labels'
import { InterventionCard } from './parts'

type Filter = 'open' | InterventionStatus

export function InterventionsPage() {
  const [filter, setFilter] = useState<Filter>('open')
  const { data, error, loading, setData } = useApi<Intervention[]>(`/api/interventions?status=${filter}`)

  return (
    <>
      <PageHeader title="Interventions" description="Support actions and follow-ups for your students, soonest follow-up first" />
      <div className="mb-6 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
          Status
          <select
            aria-label="Filter by intervention status"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            value={filter}
            onChange={(e) => setFilter(e.target.value as Filter)}
          >
            <option value="open">All open</option>
            {(Object.keys(STATUS_LABELS) as InterventionStatus[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && (
        <Card>
          <EmptyState
            icon={HeartHandshake}
            title="No interventions here"
            description="Open a student from Early warnings to record a conversation, plan or follow-up."
          />
        </Card>
      )}
      {data && data.length > 0 && (
        <div className="space-y-3">
          {data.map((i) => (
            <div key={i.id}>
              <Link to={`/warnings/students/${i.student_id}`} className="mb-1 inline-block text-sm font-medium text-indigo-700 hover:underline">
                {i.student_name} · {i.student_code}
              </Link>
              <InterventionCard
                intervention={i}
                onChange={(next) =>
                  setData((list) => {
                    if (!list) return list
                    const keep = filter === 'open' ? next.status !== 'resolved' : next.status === filter
                    return keep ? list.map((x) => (x.id === next.id ? next : x)) : list.filter((x) => x.id !== next.id)
                  })
                }
              />
            </div>
          ))}
        </div>
      )}
    </>
  )
}
