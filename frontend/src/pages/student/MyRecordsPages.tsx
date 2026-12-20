import { useAuth } from '../../auth/context'
import { Alert, PageHeader } from '../../components/ui'
import { StudentAssignmentsPanel, StudentAttendancePanel, StudentExamsPanel } from '../academics/StudentRecordPanels'

function useStudentId(): string | null {
  return useAuth().profile?.student?.id ?? null
}

function NoRecord() {
  return <Alert tone="info">Your student record is not set up yet. Please contact your administrator.</Alert>
}

export function MyAssignmentsPage() {
  const id = useStudentId()
  return (
    <>
      <PageHeader title="My assignments" description="Deadlines, submission status, marks and teacher comments" />
      {id ? <StudentAssignmentsPanel studentId={id} /> : <NoRecord />}
    </>
  )
}

export function MyAttendancePage() {
  const id = useStudentId()
  return (
    <>
      <PageHeader title="My attendance" description="Attendance percentage and history for each course" />
      {id ? <StudentAttendancePanel studentId={id} /> : <NoRecord />}
    </>
  )
}

export function MyExamsPage() {
  const id = useStudentId()
  return (
    <>
      <PageHeader title="My examinations" description="Results and teacher remarks" />
      {id ? <StudentExamsPanel studentId={id} /> : <NoRecord />}
    </>
  )
}
