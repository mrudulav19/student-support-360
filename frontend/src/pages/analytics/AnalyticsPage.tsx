import { PageHeader } from '../../components/ui'
import { TeachingAnalytics } from './TeachingAnalytics'

/** Administrator view of academic analytics across every course. */
export function AnalyticsPage() {
  return (
    <>
      <PageHeader title="Academic analytics" description="Performance, attendance and missing work across all courses" />
      <TeachingAnalytics scope="admin" />
    </>
  )
}
