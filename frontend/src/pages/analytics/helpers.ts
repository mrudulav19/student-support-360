import { useSearchParams } from 'react-router'

// Categorical slots 1-4 of the validated reference palette (light surface), in fixed order.
export const SERIES = {
  overall: '#257de0',
  assignments: '#f47230',
  exams: '#00b894',
  attendance: '#f2a600',
} as const

export const ATTENDANCE_THRESHOLD = 75

const shortDate = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' })
export function weekLabel(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return shortDate.format(new Date(y, m - 1, d))
}

/** Term (semester) and course (subject) filters, kept in the URL so a refresh keeps them. */
export function useAnalyticsFilters() {
  const [params, setParams] = useSearchParams()
  const termId = params.get('term') ?? ''
  const courseId = params.get('course') ?? ''
  const query = new URLSearchParams()
  if (termId) query.set('term_id', termId)
  if (courseId) query.set('course_id', courseId)
  const qs = query.toString()
  function update(next: { term?: string; course?: string }) {
    const merged = new URLSearchParams(params)
    for (const [key, value] of Object.entries(next)) {
      if (value) merged.set(key, value)
      else merged.delete(key)
    }
    setParams(merged, { replace: true })
  }
  return { termId, courseId, qs: qs ? `?${qs}` : '', update }
}

export function percentTone(value: number | null | undefined, goodFrom = 75, warnFrom = 50) {
  if (value === null || value === undefined) return 'neutral' as const
  return value >= goodFrom ? ('good' as const) : value >= warnFrom ? ('warning' as const) : ('critical' as const)
}
