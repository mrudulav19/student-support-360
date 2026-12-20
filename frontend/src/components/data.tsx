import type { ReactNode } from 'react'
import { titleCase } from '../lib/format'

export function Table({ head, children, empty }: { head: ReactNode[]; children: ReactNode; empty?: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
          <tr>
            {head.map((h, i) => (
              <th key={i} scope="col" className="whitespace-nowrap px-4 py-3">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">{children}</tbody>
      </table>
      {empty}
    </div>
  )
}

export function Td({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <td className={`px-4 py-3 align-top ${className}`}>{children}</td>
}

const tones: Record<string, string> = {
  green: 'bg-emerald-100 text-emerald-800',
  amber: 'bg-amber-100 text-amber-800',
  red: 'bg-rose-100 text-rose-800',
  blue: 'bg-sky-100 text-sky-800',
  slate: 'bg-slate-100 text-slate-700',
  purple: 'bg-purple-100 text-purple-800',
}

const STATUS_TONES: Record<string, keyof typeof tones> = {
  active: 'green',
  inactive: 'slate',
  suspended: 'red',
  graduated: 'purple',
  upcoming: 'blue',
  completed: 'slate',
  not_submitted: 'slate',
  submitted: 'blue',
  late: 'amber',
  graded: 'green',
  present: 'green',
  absent: 'red',
  leave: 'amber',
  missing: 'red',
}

const STATUS_LABELS: Record<string, string> = {
  not_submitted: 'Not Submitted',
  late: 'Late Submission',
}

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <span className={`inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${tones[STATUS_TONES[status] ?? 'slate']}`}>
      {label ?? STATUS_LABELS[status] ?? titleCase(status)}
    </span>
  )
}

/** Coloured percentage: green ≥ 75, amber ≥ 50, red below. */
export function PercentBadge({ value }: { value: number | null }) {
  if (value === null) return <span className="text-slate-400">—</span>
  const tone = value >= 75 ? 'text-emerald-700' : value >= 50 ? 'text-amber-700' : 'text-rose-700'
  return <span className={`font-medium ${tone}`}>{value.toFixed(1)}%</span>
}

export function Tabs<T extends string>({
  tabs,
  active,
  onChange,
}: {
  tabs: { id: T; label: string }[]
  active: T
  onChange: (id: T) => void
}) {
  return (
    <div role="tablist" className="mb-5 flex gap-1 overflow-x-auto border-b border-slate-200 [scrollbar-width:none]">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          role="tab"
          type="button"
          aria-selected={tab.id === active}
          onClick={() => onChange(tab.id)}
          className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition ${
            tab.id === active ? 'border-indigo-600 text-indigo-700' : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}
