import { BookOpenCheck, CalendarCheck, CheckCircle2, ClipboardList, Compass, type LucideIcon } from 'lucide-react'
import { Card } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { StudentCheckIn } from '../../types'

const AREA_ICON: Record<StudentCheckIn['focus'][number]['area'], LucideIcon> = {
  attendance: CalendarCheck,
  assignments: ClipboardList,
  exams: BookOpenCheck,
}

/** The student's own, gentle view of the early-warning result. No labels, scores or staff notes. */
export function CheckInCard() {
  const { data } = useApi<StudentCheckIn>('/api/warnings/me')
  if (!data?.status) return null

  if (data.status === 'on_track') {
    return (
      <Card className="mb-6 flex items-start gap-3 border-emerald-200 bg-emerald-50/60">
        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden />
        <div>
          <h2 className="font-semibold text-slate-900">{data.headline}</h2>
          <p className="text-sm text-slate-700">{data.message}</p>
        </div>
      </Card>
    )
  }

  return (
    <Card className="mb-6 border-sky-200 bg-sky-50/60">
      <section aria-label="Your academic check-in">
        <div className="flex items-start gap-3">
          <Compass className="mt-0.5 h-5 w-5 shrink-0 text-sky-700" aria-hidden />
          <div className="min-w-0 flex-1">
            <h2 className="font-semibold text-slate-900">{data.headline}</h2>
            <p className="text-sm text-slate-700">{data.message}</p>
            <ul className="mt-3 space-y-1.5">
              {data.focus.map((f) => {
                const Icon = AREA_ICON[f.area]
                return (
                  <li key={f.text} className="flex items-start gap-2 text-sm text-slate-800">
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" aria-hidden /> {f.text}
                  </li>
                )
              })}
            </ul>
            {data.tips.length > 0 && (
              <div className="mt-3 border-t border-sky-200 pt-3">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">What can help</p>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {data.tips.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </section>
    </Card>
  )
}
