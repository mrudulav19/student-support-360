import { Link } from 'react-router'
import { BookOpen, GraduationCap, Presentation, ShieldCheck, UserCheck, Users } from 'lucide-react'
import { Alert, Card, PageHeader, Spinner, StatCard } from '../../components/ui'
import { useApi } from '../../lib/useApi'
import type { AdminStats } from '../../types'

export function AdminDashboard() {
  const { data, error, loading } = useApi<AdminStats>('/api/admin/stats')

  return (
    <>
      <PageHeader title="Administrator dashboard" description="Institution-wide overview" />
      {loading && <Spinner />}
      {error && <Alert tone="error">{error}</Alert>}
      {data && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard label="Total users" value={data.total_users} icon={Users} />
          <StatCard label="Students" value={data.students} icon={GraduationCap} />
          <StatCard label="Teachers" value={data.teachers} icon={Presentation} />
          <StatCard label="Administrators" value={data.admins} icon={ShieldCheck} />
          <StatCard label="Courses" value={data.courses} icon={BookOpen} />
          <StatCard label="Enrollments" value={data.enrollments} icon={UserCheck} />
        </div>
      )}
      <Card className="mt-6">
        <h2 className="font-semibold">Manage access</h2>
        <p className="mt-1 text-sm text-slate-500">
          New sign-ups are students. Promote staff accounts to Teacher or Administrator from the user list.
        </p>
        <Link to="/admin/users" className="mt-3 inline-block text-sm font-medium text-indigo-600 hover:text-indigo-700">
          Open users &amp; roles →
        </Link>
      </Card>
    </>
  )
}
