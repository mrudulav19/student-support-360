import type { InterventionStatus, WarningCategory } from '../../types'

export const CATEGORY_LABELS: Record<WarningCategory, string> = {
  on_track: 'On Track',
  needs_attention: 'Needs Attention',
  support_recommended: 'Support Recommended',
}

export const STATUS_LABELS: Record<InterventionStatus, string> = {
  pending: 'Pending',
  in_progress: 'In Progress',
  follow_up_scheduled: 'Follow-up Scheduled',
  resolved: 'Resolved',
}
